"""PRIME core application bootstrap, wiring, and graceful lifecycle management."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from prime.config.settings import (
    _PROFILE_CTX_DEFAULTS,
    ActivationConfig,
    HardwareAIConfig,
    LanguageMode,
    MemoryProfile,
    PrimeConfig,
    VoiceConfig,
    load_config,
    save_config_toml,
)
from prime.core.events import AssistantState, EventBus
from prime.intelligence.context.assembler import ContextAssembler
from prime.intelligence.generation.service import GenerationConfig
from prime.intelligence.memory.schema import (
    ConversationRecord,
    MemoryEntry,
    MessageRecord,
)
from prime.intelligence.memory.store import MemoryStore
from prime.intelligence.models.registry import ModelRegistry
from prime.intelligence.providers.base import LLMProvider, StreamChunk
from prime.intelligence.providers.mlx_provider import MLXProvider
from prime.intelligence.runtime.manager import (
    LocalAIRuntime,
    RuntimeSnapshot,
    RuntimeState,
    default_budget_for_profile,
)
from prime.logging.logger import configure_logging, log_event
from prime.plugins.contracts import PluginRegistry
from prime.security.manager import SecurityManager
from prime.security.policy import PermissionDeniedError
from prime.security.tiers import ConfirmationHandler, PermissionState
from prime.system.base import PlatformKind, SystemController
from prime.system.factory import create_system_controller
from prime.system.macos.launch_agent import LaunchAgentManager
from prime.voice.contracts import ActivationSnapshot, STTResult
from prime.voice.monitor_hub import HubMode
from prime.voice.service import VoiceCoordinator, VoiceStatusSnapshot
from prime.voice.stt.registry import STTModelRegistry
from prime.voice.wake.registry import WakeModelRegistry


@dataclass(frozen=True, slots=True)
class PrimeStatusSnapshot:
    app_name: str
    bundle_id: str
    version: str
    state: AssistantState
    platform: PlatformKind
    schema_version: int
    fts5_enabled: bool
    memory_profile: str
    language_mode: str
    local_only: bool


@dataclass(frozen=True, slots=True)
class TextSubmitResult:
    """Result of submitting a text prompt to PRIME without fabricating AI replies."""

    accepted: bool
    user_text: str
    backend_connected: bool
    system_notice: str
    conversation_id: int | None = None
    assistant_text: str = ""
    tokens_generated: int = 0
    tokens_per_sec: float = 0.0
    cancelled: bool = False


class PrimeApp:
    """Coordinates PRIME core modules with clean bootstrap and shutdown."""

    def __init__(
        self,
        config: PrimeConfig,
        *,
        confirmation_handler: ConfirmationHandler | None = None,
        llm_provider: LLMProvider | None = None,
        model_registry: ModelRegistry | None = None,
        voice_coordinator: VoiceCoordinator | None = None,
        wake_registry: WakeModelRegistry | None = None,
        console_logging: bool = False,
        platform_override: str | None = None,
    ) -> None:
        self.config = config
        self.state = AssistantState.STOPPED
        self.events = EventBus()
        self.logger: logging.Logger = configure_logging(
            config.logging, config.storage.log_dir, console=console_logging
        )
        self.security = SecurityManager(
            config.security,
            confirmation_handler=confirmation_handler,
            logger=self.logger.getChild("security"),
        )
        self.system: SystemController = create_system_controller(
            config,
            self.security,
            logger=self.logger.getChild("system"),
            platform_name=platform_override,
        )
        self.memory = MemoryStore(config.storage.db_path)
        self.context = ContextAssembler(
            self.memory,
            language_mode=config.ai.language_mode,
        )
        self.plugins = PluginRegistry(config.security)
        self._model_registry = model_registry or ModelRegistry(config.storage.models_dir)
        self._llm_provider: LLMProvider = llm_provider or MLXProvider()
        self.runtime = LocalAIRuntime(
            self._model_registry,
            self._llm_provider,
            generation_config=GenerationConfig(
                memory_budget_mb=config.ai.memory_budget_mb,
                max_context_tokens=config.ai.max_context_tokens,
                max_generation_tokens=config.ai.max_generation_tokens,
            ),
            selected_model_slug=config.ai.selected_model_slug,
            logger=self.logger.getChild("runtime"),
        )
        self.runtime.subscribe(
            lambda snap: self.events.publish(
                "ai.runtime_changed",
                {
                    "state": snap.state.value,
                    "active_model": snap.active_model_name,
                    "tps": snap.tokens_per_sec,
                    "tokens": snap.last_token_count,
                },
            )
        )
        self._active_conversation_id: int | None = None
        self._push_to_talk_pressed = False
        self._schema_version = 0
        self._last_activity_ts = time.monotonic()
        self._stt_registry = STTModelRegistry(config.storage.stt_models_dir)
        self._wake_registry = wake_registry or WakeModelRegistry(config.storage.wake_models_dir)
        self.launch_agent = LaunchAgentManager(
            label=config.identity.bundle_id,
            log_dir=config.storage.log_dir,
            logger=self.logger.getChild("launch_agent"),
        )
        self.voice = voice_coordinator or VoiceCoordinator(
            config.voice,
            self._stt_registry,
            activation_config=config.activation,
            wake_registry=self._wake_registry,
            tts_models_dir=config.storage.tts_models_dir,
            double_clap_enabled=config.activation.double_clap_enabled,
            clap_threshold=config.activation.clap_threshold,
            clap_min_interval_s=config.activation.clap_min_interval_s,
            clap_max_interval_s=config.activation.clap_max_interval_s,
            logger=self.logger.getChild("voice"),
        )

    @property
    def ai_backend_connected(self) -> bool:
        return self.runtime.is_ready

    @property
    def model_registry(self) -> ModelRegistry:
        return self._model_registry

    @property
    def active_conversation_id(self) -> int | None:
        return self._active_conversation_id

    def list_conversations(self, *, limit: int = 50) -> list[ConversationRecord]:
        return self.memory.list_conversations(limit=limit)

    def create_new_conversation(self, title: str = "New Session") -> ConversationRecord:
        conv = self.memory.create_conversation(title)
        self._active_conversation_id = conv.id
        self.events.publish("conversation.changed", {"conversation_id": conv.id})
        return conv

    def select_conversation(self, conversation_id: int) -> list[MessageRecord]:
        self._active_conversation_id = conversation_id
        messages = self.memory.get_messages(conversation_id, limit=100)
        self.events.publish("conversation.changed", {"conversation_id": conversation_id})
        return messages

    def delete_conversation(self, conversation_id: int) -> bool:
        deleted = self.memory.delete_conversation(conversation_id)
        if deleted and self._active_conversation_id == conversation_id:
            self._active_conversation_id = None
        if deleted:
            self.events.publish(
                "conversation.changed", {"conversation_id": self._active_conversation_id}
            )
        return deleted

    def list_memory_notes(self, *, limit: int = 100) -> list[MemoryEntry]:
        return self.memory.list_memories(limit=limit)

    def save_memory_note(self, category: str, key: str, content: str) -> MemoryEntry:
        entry = self.memory.upsert_memory(category, key, content)
        self.events.publish("memory.changed", {"key": entry.key})
        return entry

    def delete_memory_note(self, category: str, key: str) -> bool:
        deleted = self.memory.delete_memory(category, key)
        if deleted:
            self.events.publish("memory.changed", {"key": key})
        return deleted

    def get_runtime_snapshot(self) -> RuntimeSnapshot:
        return self.runtime.snapshot()

    def _touch_activity(self) -> None:
        self._last_activity_ts = time.monotonic()

    def _rest_state(self) -> AssistantState:
        snap = self.voice.status()
        if snap.privacy_muted and snap.always_on_opted_in:
            return AssistantState.SUSPENDED
        if snap.standby_monitoring:
            return AssistantState.STANDBY
        return AssistantState.IDLE

    def load_local_model(self, slug: str | None = None) -> RuntimeSnapshot:
        if self.state == AssistantState.STOPPED:
            raise RuntimeError("PrimeApp must be bootstrapped before loading a local model.")
        self._touch_activity()
        return self.runtime.load_model(slug or self.config.ai.selected_model_slug)

    def unload_local_model(self) -> RuntimeSnapshot:
        return self.runtime.unload_model()

    def cancel_generation(self) -> RuntimeSnapshot:
        return self.runtime.cancel_generation()

    def get_voice_snapshot(self) -> VoiceStatusSnapshot:
        return self.voice.status()

    def request_microphone_access(self) -> PermissionState:
        state = self.voice.request_mic_permission()
        self.events.publish("voice.permission_changed", {"state": state.value})
        return state

    def load_stt_model(self, slug: str | None = None) -> VoiceStatusSnapshot:
        if self.state == AssistantState.STOPPED:
            raise RuntimeError("PrimeApp must be bootstrapped before loading STT.")
        self._touch_activity()
        self.voice.load_stt(slug)
        snap = self.voice.status()
        self.events.publish("voice.status_changed", {"stt_loaded": snap.stt_loaded})
        return snap

    def unload_stt_model(self) -> VoiceStatusSnapshot:
        self.voice.unload_stt()
        snap = self.voice.status()
        self.events.publish("voice.status_changed", {"stt_loaded": snap.stt_loaded})
        return snap

    def load_wake_models(self) -> VoiceStatusSnapshot:
        if self.state == AssistantState.STOPPED:
            raise RuntimeError("PrimeApp must be bootstrapped before loading wake models.")
        self.voice.load_wake_models()
        snap = self.voice.status()
        self.events.publish("voice.status_changed", {"wake_loaded": snap.wake_loaded})
        return snap

    def start_always_on_standby(self, *, allow_prompt: bool = False) -> HubMode:
        if self.state == AssistantState.STOPPED:
            raise RuntimeError("PrimeApp must be bootstrapped before starting standby.")
        self._touch_activity()
        try:
            mode = self.voice.start_always_on_standby(allow_prompt=allow_prompt)
        except PermissionDeniedError:
            self._set_state(AssistantState.PERMISSION_DENIED)
            raise
        if mode == HubMode.STANDBY:
            self._set_state(AssistantState.STANDBY)
        elif mode == HubMode.SUSPENDED_MUTED:
            self._set_state(AssistantState.SUSPENDED)
        elif mode == HubMode.MIC_UNAVAILABLE:
            self._set_state(AssistantState.MICROPHONE_UNAVAILABLE)
        self.events.publish("activation.changed", {"standby_mode": mode.value})
        return mode

    def stop_always_on_standby(self) -> None:
        self.voice.stop_always_on_standby()
        if self.state in {
            AssistantState.STANDBY,
            AssistantState.WAKE_DETECTED,
            AssistantState.SUSPENDED,
            AssistantState.MICROPHONE_UNAVAILABLE,
        }:
            self._set_state(AssistantState.IDLE)
        self.events.publish("activation.changed", {"standby_mode": HubMode.OFF.value})

    def set_privacy_muted(self, muted: bool, *, persist: bool = True) -> PrimeConfig:
        vsnap_before = self.voice.status()
        new_cfg = self.update_settings(
            privacy_muted=bool(muted),
            always_on_opted_in=(
                True
                if vsnap_before.always_on_opted_in and not self.config.activation.always_on_opted_in
                else None
            ),
            wake_word_enabled=(
                True
                if vsnap_before.wake_word_enabled and not self.config.activation.wake_word_enabled
                else None
            ),
            background_mic_enabled=(
                True
                if vsnap_before.background_mic_enabled
                and not self.config.activation.background_mic_enabled
                else None
            ),
            persist=persist,
        )
        if bool(muted):
            self._set_state(AssistantState.SUSPENDED)
        elif (
            new_cfg.activation.always_on_opted_in
            and new_cfg.activation.background_mic_enabled
            and self.voice.check_mic_permission() == PermissionState.GRANTED
        ):
            self.start_always_on_standby(allow_prompt=False)
        else:
            self._set_state(AssistantState.IDLE)
        self.events.publish("activation.changed", {"privacy_muted": bool(muted)})
        return new_cfg

    def trigger_handsfree_listening(self, *, seed_preroll_s: float = 0.0) -> None:
        """Transition into hands-free VAD listening (supports TTS barge-in)."""
        if self.state == AssistantState.STOPPED:
            return
        self._touch_activity()
        self._set_state(AssistantState.WAKE_DETECTED)
        self.voice.start_handsfree_listening(seed_preroll_s=seed_preroll_s)
        self._set_state(AssistantState.LISTENING)
        self.events.publish("activation.changed", {"handsfree_listening": True})

    def transcribe_handsfree_audio(self, samples: np.ndarray) -> STTResult:
        if self.state == AssistantState.STOPPED:
            raise RuntimeError("PrimeApp must be bootstrapped before transcribing.")
        self._touch_activity()
        self._set_state(AssistantState.TRANSCRIBING)
        try:
            result = self.voice.transcribe_samples(
                samples, language_mode=self.config.ai.language_mode
            )
            self.events.publish(
                "voice.transcribed",
                {"has_text": bool(result.text), "duration_ms": result.duration_ms},
            )
            return result
        finally:
            if (
                self.voice.monitor_hub.mode == HubMode.LISTENING_HANDSFREE
                and self.voice.status().background_mic_enabled
                and not self.voice.status().privacy_muted
            ):
                self.voice.monitor_hub.start_standby()
            if self.state == AssistantState.TRANSCRIBING:
                self._set_state(self._rest_state())

    def tick_housekeeping(self, *, now: float | None = None) -> dict[str, bool | str]:
        """Run periodic non-prompting standby permission/device checks and idle RAM unload."""
        if self.state == AssistantState.STOPPED:
            return {"health": "stopped", "unloaded_llm": False, "unloaded_stt": False}

        health = self.voice.verify_standby_health()
        if health == "permission_denied":
            self._set_state(AssistantState.PERMISSION_DENIED)
        elif health == "recovered":
            self._set_state(AssistantState.STANDBY)

        current_ts = time.monotonic() if now is None else now
        idle_s = max(0.0, current_ts - self._last_activity_ts)
        unloaded_llm = False
        unloaded_stt = False

        if idle_s >= self.config.ai.idle_unload_seconds and self.state in {
            AssistantState.IDLE,
            AssistantState.STANDBY,
        }:
            if self.runtime.is_ready:
                self.runtime.unload_model()
                unloaded_llm = True
            if self.voice.stt_provider.is_loaded:
                self.voice.unload_stt()
                unloaded_stt = True
            if self.voice.tts_manager.is_kokoro_loaded:
                self.voice.unload_tts()
            if unloaded_llm or unloaded_stt:
                log_event(
                    self.logger,
                    logging.INFO,
                    "prime.idle_models_unloaded",
                    "Reclaimed inactive MLX/Whisper memory during standby",
                    context={"unloaded_llm": unloaded_llm, "unloaded_stt": unloaded_stt},
                )
        return {"health": health, "unloaded_llm": unloaded_llm, "unloaded_stt": unloaded_stt}

    def start_voice_recording(self, *, allow_prompt: bool = True) -> VoiceStatusSnapshot:
        if self.state == AssistantState.STOPPED:
            raise RuntimeError("PrimeApp must be bootstrapped before recording.")
        self._touch_activity()
        self.voice.start_recording(allow_prompt=allow_prompt)
        self._push_to_talk_pressed = True
        self._set_state(AssistantState.LISTENING)
        snap = self.voice.status()
        self.events.publish("activation.changed", {"push_to_talk_pressed": True})
        return snap

    def stop_and_transcribe_voice(self) -> STTResult:
        if self.state == AssistantState.STOPPED:
            raise RuntimeError("PrimeApp must be bootstrapped before transcribing.")
        self._touch_activity()
        self._push_to_talk_pressed = False
        self.events.publish("activation.changed", {"push_to_talk_pressed": False})
        self._set_state(AssistantState.TRANSCRIBING)
        try:
            result = self.voice.stop_and_transcribe(language_mode=self.config.ai.language_mode)
            self.events.publish(
                "voice.transcribed",
                {"has_text": bool(result.text), "duration_ms": result.duration_ms},
            )
            return result
        finally:
            if (
                self.voice.monitor_hub.mode == HubMode.LISTENING_HANDSFREE
                and self.voice.status().background_mic_enabled
                and not self.voice.status().privacy_muted
            ):
                self.voice.monitor_hub.start_standby()
            if self.state == AssistantState.TRANSCRIBING:
                self._set_state(self._rest_state())

    def cancel_voice_recording(self) -> None:
        self._push_to_talk_pressed = False
        self.voice.cancel_voice_input()
        self._set_state(AssistantState.CANCELLED)
        self._set_state(self._rest_state())
        self.events.publish("activation.changed", {"push_to_talk_pressed": False})

    def set_double_clap_monitoring(self, enabled: bool, *, allow_prompt: bool = True) -> bool:
        if self.state == AssistantState.STOPPED:
            raise RuntimeError("PrimeApp must be bootstrapped before double-clap monitoring.")
        active = self.voice.set_double_clap_monitoring(enabled, allow_prompt=allow_prompt)
        self.events.publish("activation.changed", {"double_clap_monitoring": active})
        return active

    def speak_reply(
        self,
        text: str,
        *,
        force: bool = False,
        on_finished: Callable[[], None] | None = None,
        blocking: bool = False,
    ) -> bool:
        if self.state == AssistantState.STOPPED:
            return False
        if not self.config.voice.tts_enabled:
            return False
        if not force and not self.config.voice.tts_auto_speak:
            return False
        self._touch_activity()

        def _done() -> None:
            if self.state == AssistantState.SPEAKING:
                self._set_state(self._rest_state())
            if on_finished is not None:
                on_finished()

        started = self.voice.speak(
            text,
            language_mode=self.config.ai.language_mode,
            on_finished=_done,
            blocking=blocking,
        )
        if started:
            self._set_state(AssistantState.SPEAKING)
        return started

    def preview_voice(
        self,
        *,
        on_finished: Callable[[], None] | None = None,
        blocking: bool = False,
    ) -> bool:
        if self.state == AssistantState.STOPPED or not self.config.voice.tts_enabled:
            return False
        self._touch_activity()

        def _done() -> None:
            if self.state == AssistantState.SPEAKING:
                self._set_state(self._rest_state())
            if on_finished is not None:
                on_finished()

        started = self.voice.preview_voice(on_finished=_done, blocking=blocking)
        if started:
            self._set_state(AssistantState.SPEAKING)
        return started

    def stop_speaking(self) -> None:
        self.voice.stop_speaking()
        if self.state == AssistantState.SPEAKING:
            self._set_state(self._rest_state())

    def get_activation_snapshot(self) -> ActivationSnapshot:
        return self.voice.activation_snapshot(
            ptt_enabled=self.config.activation.push_to_talk_enabled,
            ptt_pressed=self._push_to_talk_pressed,
        )

    def set_push_to_talk(self, pressed: bool) -> ActivationSnapshot:
        """Toggle UI push-to-talk state without opening microphone hardware in Phase 03."""
        if self.state == AssistantState.STOPPED:
            raise RuntimeError("PrimeApp must be bootstrapped before changing activation state.")
        if not self.config.activation.push_to_talk_enabled:
            self._push_to_talk_pressed = False
            snap = self.get_activation_snapshot()
            self.events.publish("activation.changed", {"push_to_talk_pressed": False})
            return snap

        self._push_to_talk_pressed = bool(pressed)
        self._set_state(
            AssistantState.LISTENING if self._push_to_talk_pressed else AssistantState.IDLE
        )
        snap = self.get_activation_snapshot()
        self.events.publish(
            "activation.changed",
            {
                "push_to_talk_pressed": snap.push_to_talk_pressed,
                "push_to_talk_status": snap.push_to_talk_status.value,
            },
        )
        return snap

    def submit_text_message(
        self,
        text: str,
        *,
        on_token: Callable[[str, StreamChunk], None] | None = None,
    ) -> TextSubmitResult:
        """Process a user message locally; stream from MLX if loaded or report unavailability."""
        if self.state == AssistantState.STOPPED:
            raise RuntimeError("PrimeApp must be bootstrapped before submitting messages.")

        cleaned = text.strip()
        if not cleaned:
            return TextSubmitResult(
                accepted=False,
                user_text="",
                backend_connected=self.ai_backend_connected,
                system_notice="Message cannot be empty.",
                conversation_id=self._active_conversation_id,
            )

        if self._active_conversation_id is None:
            auto_title = cleaned[:45].rstrip() + ("..." if len(cleaned) > 45 else "")
            conv = self.memory.create_conversation(auto_title or "Desktop Session")
            self._active_conversation_id = conv.id
            self.events.publish("conversation.changed", {"conversation_id": conv.id})
        else:
            existing = self.memory.get_messages(self._active_conversation_id, limit=1)
            if not existing:
                auto_title = cleaned[:45].rstrip() + ("..." if len(cleaned) > 45 else "")
                if auto_title:
                    self.memory.rename_conversation(self._active_conversation_id, auto_title)
                    self.events.publish(
                        "conversation.changed", {"conversation_id": self._active_conversation_id}
                    )

        self._touch_activity()
        # Assemble bounded multi-turn context BEFORE inserting the new user message
        # so the current user prompt appears once at the end of the prompt sequence.
        messages = self.context.build_messages(self._active_conversation_id, cleaned)

        self.memory.add_message(
            self._active_conversation_id,
            "user",
            cleaned,
            language=self.config.ai.language_mode.value,
        )
        self._set_state(AssistantState.THINKING)
        self.events.publish(
            "conversation.user_message", {"conversation_id": self._active_conversation_id}
        )

        if not self.ai_backend_connected:
            snap = self.runtime.snapshot()
            if snap.state == RuntimeState.MODEL_AVAILABLE:
                notice = (
                    f"Model '{snap.active_model_name}' is available locally but not loaded yet. "
                    "Click 'Load Model' to start local inference."
                )
            else:
                notice = (
                    "No local AI model is installed or loaded. "
                    "Your message was saved locally; no response was fabricated."
                )
            self._set_state(AssistantState.IDLE)
            self.events.publish("conversation.backend_unavailable", {"notice": notice})
            return TextSubmitResult(
                accepted=True,
                user_text=cleaned,
                backend_connected=False,
                system_notice=notice,
                conversation_id=self._active_conversation_id,
            )

        try:
            response = self.runtime.generate_stream(messages, on_token=on_token)
        except Exception as exc:
            self._set_state(AssistantState.IDLE)
            err_notice = f"Local generation failed: {exc}"
            self.events.publish("conversation.generation_error", {"error": err_notice})
            return TextSubmitResult(
                accepted=True,
                user_text=cleaned,
                backend_connected=False,
                system_notice=err_notice,
                conversation_id=self._active_conversation_id,
            )

        if response.text and not response.cancelled:
            self.memory.add_message(
                self._active_conversation_id,
                "assistant",
                response.text,
                language=self.config.ai.language_mode.value,
            )

        self._set_state(self._rest_state())
        return TextSubmitResult(
            accepted=True,
            user_text=cleaned,
            backend_connected=True,
            system_notice="Generation cancelled." if response.cancelled else "",
            conversation_id=self._active_conversation_id,
            assistant_text=response.text,
            tokens_generated=response.tokens_generated,
            tokens_per_sec=response.tokens_per_sec,
            cancelled=response.cancelled,
        )

    def update_settings(
        self,
        *,
        double_clap_enabled: bool | None = None,
        always_on_opted_in: bool | None = None,
        wake_word_enabled: bool | None = None,
        background_mic_enabled: bool | None = None,
        privacy_muted: bool | None = None,
        wake_phrase: str | None = None,
        wake_threshold: float | None = None,
        vad_silence_s: float | None = None,
        launch_at_login_enabled: bool | None = None,
        idle_unload_seconds: int | None = None,
        language_mode: LanguageMode | None = None,
        memory_profile: MemoryProfile | None = None,
        selected_model_slug: str | None = None,
        stt_model_slug: str | None = None,
        tts_enabled: bool | None = None,
        tts_auto_speak: bool | None = None,
        tts_engine: str | None = None,
        tts_gender: str | None = None,
        tts_voice: str | None = None,
        tts_speed: float | None = None,
        tts_volume: float | None = None,
        auto_load_model: bool | None = None,
        ui_theme: str | None = None,
        orb_brightness: float | None = None,
        orb_animation_intensity: float | None = None,
        orb_particle_visibility: bool | None = None,
        orb_animation_speed: float | None = None,
        orb_glow_intensity: float | None = None,
        persist: bool = True,
    ) -> PrimeConfig:
        """Update supported settings safely and optionally persist to config.toml."""
        act = self.config.activation
        new_activation = act
        if any(
            x is not None
            for x in (
                double_clap_enabled,
                always_on_opted_in,
                wake_word_enabled,
                background_mic_enabled,
                privacy_muted,
                wake_phrase,
                wake_threshold,
                vad_silence_s,
                launch_at_login_enabled,
            )
        ):
            opt_in = (
                act.always_on_opted_in if always_on_opted_in is None else bool(always_on_opted_in)
            )
            ww = act.wake_word_enabled if wake_word_enabled is None else bool(wake_word_enabled)
            dc = (
                act.double_clap_enabled
                if double_clap_enabled is None
                else bool(double_clap_enabled)
            )
            bg = (
                act.background_mic_enabled
                if background_mic_enabled is None
                else bool(background_mic_enabled)
            )
            if not opt_in:
                ww = False
                bg = False
            new_activation = ActivationConfig(
                push_to_talk_enabled=act.push_to_talk_enabled,
                double_clap_enabled=dc,
                always_on_opted_in=opt_in,
                wake_word_enabled=ww,
                background_mic_enabled=bg,
                privacy_muted=act.privacy_muted if privacy_muted is None else bool(privacy_muted),
                clap_threshold=act.clap_threshold,
                clap_min_interval_s=act.clap_min_interval_s,
                clap_max_interval_s=act.clap_max_interval_s,
                ptt_shortcut=act.ptt_shortcut,
                wake_phrase=act.wake_phrase if wake_phrase is None else wake_phrase.strip(),
                wake_score=act.wake_score,
                wake_threshold=(
                    act.wake_threshold if wake_threshold is None else float(wake_threshold)
                ),
                vad_threshold=act.vad_threshold,
                vad_silence_s=act.vad_silence_s if vad_silence_s is None else float(vad_silence_s),
                max_utterance_s=act.max_utterance_s,
                launch_at_login_enabled=(
                    act.launch_at_login_enabled
                    if launch_at_login_enabled is None
                    else bool(launch_at_login_enabled)
                ),
            )

        new_ai = self.config.ai
        if any(
            x is not None
            for x in (
                language_mode,
                memory_profile,
                selected_model_slug,
                idle_unload_seconds,
                auto_load_model,
                ui_theme,
                orb_brightness,
                orb_animation_intensity,
                orb_particle_visibility,
                orb_animation_speed,
                orb_glow_intensity,
            )
        ):
            new_profile = memory_profile or self.config.ai.memory_profile
            new_budget = default_budget_for_profile(new_profile)
            new_slug = selected_model_slug or self.config.ai.selected_model_slug
            self._model_registry.get_spec(new_slug)
            new_ai = HardwareAIConfig(
                memory_profile=new_profile,
                language_mode=language_mode or self.config.ai.language_mode,
                local_only=True,
                max_context_tokens=_PROFILE_CTX_DEFAULTS[new_profile],
                idle_unload_seconds=(
                    self.config.ai.idle_unload_seconds
                    if idle_unload_seconds is None
                    else int(idle_unload_seconds)
                ),
                selected_model_slug=new_slug,
                memory_budget_mb=new_budget,
                max_generation_tokens=self.config.ai.max_generation_tokens,
                auto_load_model=(
                    self.config.ai.auto_load_model
                    if auto_load_model is None
                    else bool(auto_load_model)
                ),
                ui_theme=(
                    self.config.ai.ui_theme if ui_theme is None else str(ui_theme).strip().lower()
                ),
                orb_brightness=(
                    self.config.ai.orb_brightness
                    if orb_brightness is None
                    else float(orb_brightness)
                ),
                orb_animation_intensity=(
                    self.config.ai.orb_animation_intensity
                    if orb_animation_intensity is None
                    else float(orb_animation_intensity)
                ),
                orb_particle_visibility=(
                    self.config.ai.orb_particle_visibility
                    if orb_particle_visibility is None
                    else bool(orb_particle_visibility)
                ),
                orb_animation_speed=(
                    self.config.ai.orb_animation_speed
                    if orb_animation_speed is None
                    else float(orb_animation_speed)
                ),
                orb_glow_intensity=(
                    self.config.ai.orb_glow_intensity
                    if orb_glow_intensity is None
                    else float(orb_glow_intensity)
                ),
            )
            self.runtime.select_model(new_slug)
            self.runtime.update_memory_budget(
                new_budget, new_ai.max_context_tokens, new_ai.max_generation_tokens
            )


        new_voice = self.config.voice
        if any(
            x is not None
            for x in (
                stt_model_slug,
                tts_enabled,
                tts_auto_speak,
                tts_engine,
                tts_gender,
                tts_voice,
                tts_speed,
                tts_volume,
            )
        ):
            target_stt = stt_model_slug or self.config.voice.stt_model_slug
            self._stt_registry.get_spec(target_stt)
            new_voice = VoiceConfig(
                stt_model_slug=target_stt,
                tts_enabled=(
                    self.config.voice.tts_enabled if tts_enabled is None else bool(tts_enabled)
                ),
                tts_auto_speak=(
                    self.config.voice.tts_auto_speak
                    if tts_auto_speak is None
                    else bool(tts_auto_speak)
                ),
                tts_engine=tts_engine or self.config.voice.tts_engine,
                tts_gender=tts_gender or self.config.voice.tts_gender,
                tts_voice=tts_voice or self.config.voice.tts_voice,
                tts_speed=self.config.voice.tts_speed if tts_speed is None else float(tts_speed),
                tts_volume=(
                    self.config.voice.tts_volume if tts_volume is None else float(tts_volume)
                ),
            )
            if stt_model_slug and self.voice.stt_provider.is_loaded:
                self.voice.unload_stt()

        self.config = replace(self.config, activation=new_activation, ai=new_ai, voice=new_voice)
        self.voice.update_config(
            self.config.voice,
            double_clap_enabled=self.config.activation.double_clap_enabled,
            activation_config=self.config.activation,
        )
        self.context = ContextAssembler(self.memory, language_mode=self.config.ai.language_mode)
        if persist:
            save_config_toml(self.config)
        self.events.publish("config.updated", self.config.to_safe_dict())
        return self.config

    @classmethod
    def from_environment(
        cls,
        *,
        config_path: Path | None = None,
        confirmation_handler: ConfirmationHandler | None = None,
        console_logging: bool = False,
    ) -> PrimeApp:
        cfg = load_config(config_path=config_path)
        return cls(
            cfg,
            confirmation_handler=confirmation_handler,
            console_logging=console_logging,
        )

    def bootstrap(self) -> PrimeStatusSnapshot:
        """Initialize local storage, verify adapters, and transition to IDLE."""
        if self.state != AssistantState.STOPPED:
            return self.status()

        self._set_state(AssistantState.STARTING)
        self._schema_version = self.memory.initialize()
        self._set_state(AssistantState.IDLE)

        log_event(
            self.logger,
            logging.INFO,
            "prime.bootstrap",
            "PRIME core foundation initialized",
            context={
                "bundle_id": self.config.identity.bundle_id,
                "platform": self.system.platform_kind.value,
                "schema_version": self._schema_version,
                "fts5_enabled": self.memory.fts5_enabled,
                "memory_profile": self.config.ai.memory_profile.value,
                "language_mode": self.config.ai.language_mode.value,
            },
        )
        return self.status()

    def status(self) -> PrimeStatusSnapshot:
        return PrimeStatusSnapshot(
            app_name=self.config.identity.app_name,
            bundle_id=self.config.identity.bundle_id,
            version=self.config.identity.version,
            state=self.state,
            platform=self.system.platform_kind,
            schema_version=self._schema_version,
            fts5_enabled=self.memory.fts5_enabled,
            memory_profile=self.config.ai.memory_profile.value,
            language_mode=self.config.ai.language_mode.value,
            local_only=self.config.ai.local_only,
        )

    def shutdown(self) -> None:
        if self.state == AssistantState.STOPPED:
            return
        self._set_state(AssistantState.SHUTTING_DOWN)
        self.voice.shutdown()
        self.runtime.unload_model()
        self.plugins.unregister_all()
        self.memory.close()
        log_event(
            self.logger,
            logging.INFO,
            "prime.shutdown",
            "PRIME core shutdown complete",
        )
        self._set_state(AssistantState.STOPPED)

    def _set_state(self, new_state: AssistantState) -> None:
        old_state = self.state
        self.state = new_state
        self.events.publish(
            "assistant.state_changed",
            {"from": old_state.value, "to": new_state.value},
        )

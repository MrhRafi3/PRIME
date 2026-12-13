"""Cohesive local voice pipeline coordinator (PTT, Double-Clap, Always-On Wake, STT, TTS)."""

from __future__ import annotations

import contextlib
import logging
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from prime.config.settings import ActivationConfig, LanguageMode, VoiceConfig
from prime.logging.logger import get_logger, log_event
from prime.security.policy import PermissionDeniedError
from prime.security.tiers import PermissionState
from prime.voice.audio_capture import AudioCaptureConfig, AudioCaptureSession
from prime.voice.contracts import (
    ActivationSnapshot,
    ActivationStatus,
    SpeechLanguage,
    STTResult,
    VoicePipelineError,
    WakeDetectionResult,
)
from prime.voice.double_clap import DoubleClapConfig, DoubleClapMonitor
from prime.voice.monitor_hub import AudioMonitorHub, HubMode, MonitorHubConfig
from prime.voice.permissions import check_microphone_permission, request_microphone_permission
from prime.voice.stt.registry import STTModelRegistry
from prime.voice.stt.whisper_provider import WhisperCppSTTProvider
from prime.voice.tts.avspeech_provider import AVSpeechTTSProvider, LocalVoiceInfo
from prime.voice.tts.manager import TTSEngineInfo, TTSManager, TTSVoiceOption
from prime.voice.wake.registry import WakeModelRegistry
from prime.voice.wake.sherpa_provider import SherpaWakeWordEngine, SileroVADDetector


@dataclass(frozen=True, slots=True)
class VoiceStatusSnapshot:
    mic_permission: PermissionState
    recording: bool
    transcribing: bool
    speaking: bool
    double_clap_enabled: bool
    double_clap_monitoring: bool
    stt_loaded: bool
    stt_model_slug: str
    stt_model_available: bool
    tts_enabled: bool
    tts_auto_speak: bool
    tts_engine: str
    tts_gender: str
    tts_voice: str
    tts_speed: float
    tts_volume: float
    kokoro_installed: bool = False
    kokoro_loaded: bool = False
    always_on_opted_in: bool = False
    wake_word_enabled: bool = False
    background_mic_enabled: bool = False
    standby_monitoring: bool = False
    privacy_muted: bool = False
    wake_models_available: bool = False
    wake_loaded: bool = False
    mic_unavailable: bool = False


class VoiceCoordinator:
    """Coordinates local audio capture, Whisper STT, AVSpeech TTS, Double-Clap, and Wake."""

    def __init__(
        self,
        voice_config: VoiceConfig,
        stt_registry: STTModelRegistry,
        *,
        activation_config: ActivationConfig | None = None,
        wake_registry: WakeModelRegistry | None = None,
        tts_models_dir=None,
        double_clap_enabled: bool = False,
        clap_threshold: int = 2000,
        clap_min_interval_s: float = 0.1,
        clap_max_interval_s: float = 0.8,
        stt_provider: WhisperCppSTTProvider | None = None,
        tts_provider: AVSpeechTTSProvider | None = None,
        tts_manager: TTSManager | None = None,
        wake_engine: SherpaWakeWordEngine | None = None,
        vad_detector: SileroVADDetector | None = None,
        permission_checker: Callable[[], PermissionState] | None = None,
        permission_requester: Callable[[], PermissionState] | None = None,
        capture_factory: Callable[..., AudioCaptureSession] | None = None,
        hub_stream_factory: Callable[..., object] | None = None,
        device_checker: Callable[[], bool] | None = None,
        on_level: Callable[[float, float], None] | None = None,
        on_double_clap: Callable[[], None] | None = None,
        on_wake: Callable[[WakeDetectionResult], None] | None = None,
        on_utterance_ready: Callable[[np.ndarray], None] | None = None,
        on_mic_issue: Callable[[str], None] | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self._config = voice_config
        self._activation = activation_config or ActivationConfig(
            double_clap_enabled=bool(double_clap_enabled),
            clap_threshold=clap_threshold,
            clap_min_interval_s=clap_min_interval_s,
            clap_max_interval_s=clap_max_interval_s,
        )
        self._stt_registry = stt_registry
        self._wake_registry = wake_registry
        self._stt = stt_provider or WhisperCppSTTProvider()
        self._tts_provider = tts_provider
        if tts_manager is not None:
            self._tts = tts_manager
        else:
            from pathlib import Path

            resolved_tts_dir = tts_models_dir or (stt_registry.stt_dir.parent / "tts")
            self._tts = TTSManager(
                Path(resolved_tts_dir),
                voice_config,
                avspeech=tts_provider,
            )
        self._wake = wake_engine or SherpaWakeWordEngine(
            wake_phrase=self._activation.wake_phrase,
            boost_score=self._activation.wake_score,
            trigger_threshold=self._activation.wake_threshold,
        )
        self._vad = vad_detector or SileroVADDetector(
            threshold=self._activation.vad_threshold,
            min_silence_s=self._activation.vad_silence_s,
            max_speech_s=self._activation.max_utterance_s,
        )

        self._double_clap_enabled = bool(self._activation.double_clap_enabled)
        self._always_on_opted_in = bool(self._activation.always_on_opted_in)
        self._wake_word_enabled = bool(self._activation.wake_word_enabled)
        self._background_mic_enabled = bool(self._activation.background_mic_enabled)
        self._privacy_muted = bool(self._activation.privacy_muted)

        self._perm_check = permission_checker or check_microphone_permission
        self._perm_request = permission_requester or request_microphone_permission
        self._on_level = on_level
        self._on_double_clap = on_double_clap
        self._on_wake = on_wake
        self._on_utterance_ready = on_utterance_ready
        self._on_mic_issue = on_mic_issue
        self._logger = logger or get_logger("prime.voice")

        if capture_factory is not None:
            self._capture = capture_factory(on_level=self._handle_level)
        else:
            self._capture = AudioCaptureSession(
                AudioCaptureConfig(),
                on_level=self._handle_level,
            )

        self._clap_config = DoubleClapConfig(
            rms_threshold=max(0.01, min(0.5, self._activation.clap_threshold / 32768.0)),
            min_interval_s=self._activation.clap_min_interval_s,
            max_interval_s=self._activation.clap_max_interval_s,
        )
        self._clap_monitor = DoubleClapMonitor(
            self._clap_config,
            on_detected=self._handle_double_clap,
        )
        self._hub = AudioMonitorHub(
            MonitorHubConfig(
                silence_endpoint_seconds=self._activation.vad_silence_s,
                max_utterance_seconds=self._activation.max_utterance_s,
            ),
            clap_config=self._clap_config,
            wake_engine=self._wake,
            vad_detector=self._vad,
            stream_factory=hub_stream_factory,
            device_checker=device_checker,
            on_wake=self._handle_wake_detected,
            on_double_clap=self._handle_double_clap,
            on_utterance_ready=self._handle_utterance_ready,
            on_level=self._handle_level,
            on_device_lost=self._handle_device_lost,
        )
        self._transcribing = False
        self._mic_requested_explicitly = False

    @property
    def stt_provider(self) -> WhisperCppSTTProvider:
        return self._stt

    @property
    def tts_manager(self) -> TTSManager:
        return self._tts

    @property
    def tts_provider(self) -> AVSpeechTTSProvider | TTSManager:
        return self._tts_provider or self._tts

    @property
    def wake_engine(self) -> SherpaWakeWordEngine:
        return self._wake

    @property
    def monitor_hub(self) -> AudioMonitorHub:
        return self._hub

    def _handle_level(self, level: float, elapsed_s: float) -> None:
        if self._on_level is not None:
            self._on_level(level, elapsed_s)

    def _handle_double_clap(self) -> None:
        log_event(
            self._logger,
            logging.INFO,
            "voice.double_clap_detected",
            "Opt-in double-clap trigger confirmed locally",
        )
        if self._on_double_clap is not None:
            self._on_double_clap()

    def _handle_wake_detected(self, result: WakeDetectionResult) -> None:
        log_event(
            self._logger,
            logging.INFO,
            "voice.wake_detected",
            "Local offline wake phrase detected",
            context={"latency_ms": result.latency_ms},
        )
        if self._on_wake is not None:
            self._on_wake(result)

    def _handle_utterance_ready(self, audio: np.ndarray) -> None:
        if self._on_utterance_ready is not None:
            self._on_utterance_ready(audio)

    def _handle_device_lost(self, reason: str) -> None:
        log_event(
            self._logger,
            logging.WARNING,
            "voice.mic_unavailable",
            f"Microphone stream interrupted: {reason}",
        )
        if self._on_mic_issue is not None:
            self._on_mic_issue("microphone_unavailable")

    def set_level_callback(self, callback: Callable[[float, float], None] | None) -> None:
        self._on_level = callback

    def set_double_clap_callback(self, callback: Callable[[], None] | None) -> None:
        self._on_double_clap = callback

    def set_wake_callback(self, callback: Callable[[WakeDetectionResult], None] | None) -> None:
        self._on_wake = callback

    def set_utterance_callback(self, callback: Callable[[np.ndarray], None] | None) -> None:
        self._on_utterance_ready = callback

    def set_mic_issue_callback(self, callback: Callable[[str], None] | None) -> None:
        self._on_mic_issue = callback

    def update_config(
        self,
        config: VoiceConfig,
        *,
        double_clap_enabled: bool,
        activation_config: ActivationConfig | None = None,
    ) -> None:
        self._config = config
        self._double_clap_enabled = bool(double_clap_enabled)
        if activation_config is not None:
            self._activation = activation_config
            self._always_on_opted_in = bool(activation_config.always_on_opted_in)
            self._wake_word_enabled = bool(activation_config.wake_word_enabled)
            self._background_mic_enabled = bool(activation_config.background_mic_enabled)
            self._privacy_muted = bool(activation_config.privacy_muted)
            self._double_clap_enabled = bool(activation_config.double_clap_enabled)
            self._wake.configure(
                wake_phrase=activation_config.wake_phrase,
                boost_score=activation_config.wake_score,
                trigger_threshold=activation_config.wake_threshold,
            )

        self._tts.configure(config)
        self._hub.set_triggers(
            wake_enabled=self._wake_word_enabled and self._background_mic_enabled,
            double_clap_enabled=self._double_clap_enabled,
            privacy_muted=self._privacy_muted,
        )
        if not self._double_clap_enabled and self._clap_monitor.is_monitoring:
            self._clap_monitor.stop()
        if (
            self._privacy_muted or not (self._background_mic_enabled or self._double_clap_enabled)
        ) and self._hub.is_stream_active:
            self._hub.stop_standby()

    def check_mic_permission(self) -> PermissionState:
        """Non-prompting check of macOS microphone TCC status."""
        return self._perm_check()

    def request_mic_permission(self) -> PermissionState:
        """Explicit user-initiated microphone permission request."""
        self._mic_requested_explicitly = True
        return self._perm_request()

    def _ensure_mic_permission(self, *, allow_prompt: bool = True) -> PermissionState:
        state = self._perm_check()
        if state == PermissionState.NOT_DETERMINED and allow_prompt:
            state = self.request_mic_permission()
        if state != PermissionState.GRANTED:
            raise PermissionDeniedError(
                f"Microphone permission is {state.value}. "
                "Enable Microphone access in macOS System Settings -> Privacy & Security."
            )
        return state

    def verify_standby_health(self) -> str:
        """Check passive TCC & device status during always-on standby."""
        perm = self._perm_check()
        if perm != PermissionState.GRANTED and self._hub.is_stream_active:
            self._hub.stop_standby()
            return "permission_denied"
        if (
            self._hub.mode == HubMode.MIC_UNAVAILABLE
            and not self._privacy_muted
            and self._background_mic_enabled
            and perm == PermissionState.GRANTED
        ):
            new_mode = self._hub.start_standby()
            if new_mode == HubMode.STANDBY:
                return "recovered"
        return "ok"

    def status(self) -> VoiceStatusSnapshot:
        slug = self._config.stt_model_slug
        wake_avail = self._wake_registry.is_ready() if self._wake_registry is not None else False
        return VoiceStatusSnapshot(
            mic_permission=self._perm_check(),
            recording=self._capture.is_active
            or self._hub.mode in {HubMode.LISTENING_PTT, HubMode.LISTENING_HANDSFREE},
            transcribing=self._transcribing,
            speaking=self._tts.is_speaking,
            double_clap_enabled=self._double_clap_enabled,
            double_clap_monitoring=self._clap_monitor.is_monitoring
            or (self._double_clap_enabled and self._hub.mode == HubMode.STANDBY),
            stt_loaded=self._stt.is_loaded,
            stt_model_slug=slug,
            stt_model_available=self._stt_registry.is_installed(slug),
            tts_enabled=self._config.tts_enabled,
            tts_auto_speak=self._config.tts_auto_speak,
            tts_engine=self._tts.active_engine,
            tts_gender=self._config.tts_gender,
            tts_voice=self._config.tts_voice,
            tts_speed=self._config.tts_speed,
            tts_volume=self._config.tts_volume,
            kokoro_installed=self._tts.is_kokoro_installed,
            kokoro_loaded=self._tts.is_kokoro_loaded,
            always_on_opted_in=self._always_on_opted_in,
            wake_word_enabled=self._wake_word_enabled,
            background_mic_enabled=self._background_mic_enabled,
            standby_monitoring=self._hub.mode == HubMode.STANDBY,
            privacy_muted=self._privacy_muted,
            wake_models_available=wake_avail,
            wake_loaded=self._wake.is_loaded,
            mic_unavailable=self._hub.mode == HubMode.MIC_UNAVAILABLE,
        )

    def activation_snapshot(self, *, ptt_enabled: bool, ptt_pressed: bool) -> ActivationSnapshot:
        ptt_status = (
            ActivationStatus.ACTIVE
            if ptt_pressed
            else (ActivationStatus.READY if ptt_enabled else ActivationStatus.DISABLED)
        )
        clap_active = self._clap_monitor.is_monitoring or (
            self._double_clap_enabled and self._hub.mode == HubMode.STANDBY
        )
        clap_status = (
            ActivationStatus.MUTED
            if self._privacy_muted and self._double_clap_enabled
            else (
                ActivationStatus.ACTIVE
                if clap_active
                else (
                    ActivationStatus.READY
                    if self._double_clap_enabled
                    else ActivationStatus.DISABLED
                )
            )
        )
        wake_status = (
            ActivationStatus.MUTED
            if self._privacy_muted and self._wake_word_enabled
            else (
                ActivationStatus.ACTIVE
                if (self._wake_word_enabled and self._hub.mode == HubMode.STANDBY)
                else (
                    ActivationStatus.READY if self._wake_word_enabled else ActivationStatus.DISABLED
                )
            )
        )
        return ActivationSnapshot(
            push_to_talk_pressed=ptt_pressed,
            push_to_talk_status=ptt_status,
            double_clap_enabled=self._double_clap_enabled,
            double_clap_status=clap_status,
            microphone_permission_requested=self._mic_requested_explicitly,
            wake_word_enabled=self._wake_word_enabled,
            wake_word_status=wake_status,
            background_mic_enabled=self._background_mic_enabled,
            privacy_muted=self._privacy_muted,
        )

    def load_wake_models(self) -> None:
        if self._wake_registry is None:
            raise VoicePipelineError("Wake model registry is not configured.")
        if not self._wake_registry.is_ready():
            raise FileNotFoundError(
                f"Wake/VAD models missing under {self._wake_registry.wake_dir!s}."
            )
        if not self._wake.is_loaded:
            self._wake.load(self._wake_registry)
        if not self._vad.is_loaded:
            self._vad.load(self._wake_registry)
        log_event(self._logger, logging.INFO, "voice.wake_loaded", "Offline wake-word & VAD loaded")

    def unload_wake_models(self) -> None:
        self._wake.unload()
        self._vad.unload()

    def start_always_on_standby(self, *, allow_prompt: bool = False) -> HubMode:
        if not self._always_on_opted_in or not self._background_mic_enabled:
            raise VoicePipelineError(
                "Always-On standby requires explicit opt-in in PRIME Settings."
            )
        if self._privacy_muted:
            self._hub.set_triggers(privacy_muted=True)
            return self._hub.mode
        self._ensure_mic_permission(allow_prompt=allow_prompt)
        if self._wake_word_enabled and not self._wake.is_loaded:
            self.load_wake_models()
        self._hub.set_triggers(
            wake_enabled=self._wake_word_enabled,
            double_clap_enabled=self._double_clap_enabled,
            privacy_muted=False,
        )
        mode = self._hub.start_standby()
        log_event(
            self._logger,
            logging.INFO,
            "voice.standby_started",
            f"Always-On standby hub active in mode {mode.value}",
        )
        return mode

    def stop_always_on_standby(self) -> None:
        self._hub.stop_standby()

    def set_privacy_muted(self, muted: bool) -> None:
        self._privacy_muted = bool(muted)
        self._hub.set_triggers(privacy_muted=self._privacy_muted)
        if self._privacy_muted and self._clap_monitor.is_monitoring:
            self._clap_monitor.stop()
        log_event(
            self._logger,
            logging.INFO,
            "voice.privacy_mute_changed",
            "Microphone privacy mute updated",
            context={"privacy_muted": self._privacy_muted},
        )

    def load_stt(self, slug: str | None = None) -> None:
        target_slug = slug or self._config.stt_model_slug
        if not self._stt_registry.is_installed(target_slug):
            raise FileNotFoundError(
                f"STT model '{target_slug}' is not installed under {self._stt_registry.stt_dir}."
            )
        model_path = self._stt_registry.resolve_model_path(target_slug)
        self._stt.load(target_slug, model_path)
        log_event(
            self._logger,
            logging.INFO,
            "voice.stt_loaded",
            "Offline Whisper STT model loaded",
            context={"stt_model": target_slug},
        )

    def unload_stt(self) -> None:
        self._stt.unload()
        log_event(self._logger, logging.INFO, "voice.stt_unloaded", "Offline STT model unloaded")

    def start_recording(self, *, allow_prompt: bool = True) -> None:
        self._ensure_mic_permission(allow_prompt=allow_prompt)
        # Barge-in: stop TTS before capturing user speech
        if self._tts.is_speaking:
            self._tts.stop()
        if self._clap_monitor.is_monitoring:
            self._clap_monitor.stop()
        if self._hub.is_stream_active:
            self._hub.stop_standby()
        self._capture.start()
        log_event(self._logger, logging.INFO, "voice.recording_started", "Push-to-talk capture on")

    def start_handsfree_listening(self, *, seed_preroll_s: float = 0.0) -> None:
        self._ensure_mic_permission(allow_prompt=False)
        if self._tts.is_speaking:
            self._tts.stop()
        self._hub.begin_handsfree_capture(seed_preroll_s=seed_preroll_s)

    def transcribe_samples(
        self,
        samples: np.ndarray,
        *,
        language_mode: LanguageMode = LanguageMode.ENGLISH,
    ) -> STTResult:
        _ = language_mode
        try:
            if samples.size == 0:
                return STTResult(text="", language=SpeechLanguage.ENGLISH)
            if not self._stt.is_loaded:
                self.load_stt()
            self._transcribing = True
            return self._stt.transcribe_array(
                samples, sample_rate=16000, language=SpeechLanguage.ENGLISH
            )
        finally:
            self._transcribing = False
            if samples.size > 0:
                samples.fill(0.0)

    def stop_and_transcribe(
        self,
        *,
        language_mode: LanguageMode = LanguageMode.ENGLISH,
    ) -> STTResult:
        samples = self._capture.stop_and_consume()
        try:
            return self.transcribe_samples(samples, language_mode=language_mode)
        finally:
            if (
                self._background_mic_enabled
                and not self._privacy_muted
                and self._perm_check() == PermissionState.GRANTED
            ):
                with contextlib.suppress(VoicePipelineError, FileNotFoundError):
                    self.start_always_on_standby(allow_prompt=False)
            elif (
                self._double_clap_enabled
                and not self._privacy_muted
                and (self._perm_check() == PermissionState.GRANTED)
            ):
                with contextlib.suppress(VoicePipelineError):
                    self._clap_monitor.start()

    def cancel_voice_input(self) -> None:
        self._capture.cancel()
        self._hub.cancel_capture(
            return_to_standby=(
                self._background_mic_enabled
                and self._always_on_opted_in
                and not self._privacy_muted
            )
        )
        self._stt.cancel()
        self._transcribing = False
        log_event(self._logger, logging.INFO, "voice.cancelled", "Voice capture/STT cancelled")

    def set_double_clap_monitoring(self, enabled: bool, *, allow_prompt: bool = True) -> bool:
        if not enabled:
            self._clap_monitor.stop()
            if not (self._wake_word_enabled and self._background_mic_enabled):
                self._hub.stop_standby()
            return False
        if not self._double_clap_enabled:
            raise VoicePipelineError(
                "Double-clap activation is disabled. Opt in via Settings before monitoring."
            )
        if self._privacy_muted:
            raise VoicePipelineError("Microphone privacy mute is active.")
        self._ensure_mic_permission(allow_prompt=allow_prompt)
        self._clap_monitor.start()
        log_event(
            self._logger,
            logging.INFO,
            "voice.double_clap_monitoring_started",
            "Opt-in double-clap transient monitoring active",
        )
        return True

    def speak(
        self,
        text: str,
        *,
        language_mode: LanguageMode = LanguageMode.ENGLISH,
        on_finished: Callable[[], None] | None = None,
        blocking: bool = False,
    ) -> bool:
        _ = language_mode
        if not self._config.tts_enabled:
            if on_finished is not None:
                on_finished()
            return False
        if self._tts_provider is not None:
            return self._tts_provider.speak(
                text,
                language=SpeechLanguage.ENGLISH,
                on_finished=on_finished,
                blocking=blocking,
            )
        return self._tts.speak(text, on_finished=on_finished, blocking=blocking)

    def preview_voice(
        self,
        *,
        on_finished: Callable[[], None] | None = None,
        blocking: bool = False,
    ) -> bool:
        if not self._config.tts_enabled:
            if on_finished is not None:
                on_finished()
            return False
        if self._tts_provider is not None:
            return self._tts_provider.speak(
                "Hello, I am PRIME, running privately on your Mac.",
                language=SpeechLanguage.ENGLISH,
                on_finished=on_finished,
                blocking=blocking,
            )
        return self._tts.preview_voice(on_finished=on_finished, blocking=blocking)

    def stop_speaking(self) -> None:
        if self._tts_provider is not None:
            self._tts_provider.stop()
        self._tts.stop()

    def unload_tts(self) -> None:
        self._tts.unload()

    def available_tts_engines(self) -> tuple[TTSEngineInfo, ...]:
        return self._tts.available_engines()

    def list_available_voices(
        self, *, engine: str | None = None, gender: str | None = None
    ) -> tuple[TTSVoiceOption | LocalVoiceInfo, ...]:
        if self._tts_provider is not None:
            return self._tts_provider.list_voices(gender=gender)
        return self._tts.list_voices(engine=engine, gender=gender)

    def shutdown(self) -> None:
        self.stop_speaking()
        self._tts.unload()
        self._clap_monitor.stop()
        self._hub.stop_standby()
        self._capture.cancel()
        self._wake.unload()
        self._vad.unload()
        self._stt.unload()

"""Phase 06 offline Always-On wake-word, VAD, hub, LaunchAgent, and lifecycle tests."""

from __future__ import annotations

import shutil
import socket
import subprocess
import tempfile
import threading
import wave
from pathlib import Path

import numpy as np
import pytest

from prime.config import ActivationConfig, ConfigError, load_config
from prime.core import AssistantState, PrimeApp
from prime.intelligence.providers import (
    GenerationRequest,
    GenerationResponse,
    ModelSpec,
    ProviderMemoryReport,
    ProviderStatus,
    StreamChunk,
)
from prime.intelligence.runtime import RuntimeState
from prime.security.policy import (
    ActionDeniedError,
    ConfirmationRequiredError,
)
from prime.security.tiers import ActionRequest, PermissionState
from prime.system.macos.launch_agent import LaunchAgentManager
from prime.voice.audio_capture import AudioCaptureConfig, AudioCaptureSession
from prime.voice.contracts import SpeechLanguage, STTResult, WakeDetectionResult
from prime.voice.double_clap import DoubleClapConfig, DoubleClapDetector
from prime.voice.monitor_hub import AudioMonitorHub, HubMode, MonitorHubConfig
from prime.voice.service import VoiceCoordinator
from prime.voice.stt.registry import STTModelRegistry
from prime.voice.wake import (
    SherpaWakeWordEngine,
    SileroVADDetector,
    WakeModelRegistry,
    WakeModelSecurityError,
)


class _FakeStream:
    def __init__(self, *, callback=None, fail_start: bool = False, **_kwargs) -> None:
        self.callback = callback
        self.fail_start = fail_start
        self.started = False
        self.stopped = False
        self.closed = False

    def start(self) -> None:
        if self.fail_start:
            raise RuntimeError("fake coreaudio device disconnected")
        self.started = True

    def stop(self) -> None:
        self.stopped = True

    def close(self) -> None:
        self.closed = True


class _FakeSTT:
    def __init__(self, text: str = "Open Safari please") -> None:
        self._loaded = True
        self._text = text

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def load(self, _slug: str, _path: Path) -> None:
        self._loaded = True

    def unload(self) -> None:
        self._loaded = False

    def cancel(self) -> None:
        return None

    def transcribe_array(self, samples: np.ndarray, **kwargs) -> STTResult:
        _ = (samples, kwargs)
        return STTResult(text=self._text, language=SpeechLanguage.ENGLISH, confidence=1.0)


class _FakeTTS:
    def __init__(self) -> None:
        self.speaking = False
        self.english_voice = "Daniel"
        self.bangla_voice = "Piya"
        self.rate = 0.5
        self.volume = 0.9
        self.stopped_count = 0

    @property
    def is_speaking(self) -> bool:
        return self.speaking

    def configure(self, **_kw) -> None:
        return None

    def speak(self, text: str, **kw) -> bool:
        _ = (text, kw)
        self.speaking = True
        return True

    def stop(self) -> None:
        if self.speaking:
            self.stopped_count += 1
        self.speaking = False

    def list_voices(self):
        return ()


class _FakeLLM:
    def __init__(self, reply: str = "Opening Safari locally.") -> None:
        self._loaded = True
        self._reply = reply

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    @property
    def active_model_id(self) -> str | None:
        return "qwen2.5-1.5b-4bit" if self._loaded else None

    def initialize(self) -> None:
        return None

    def is_model_available(self, _path: Path) -> bool:
        return True

    def status(self) -> ProviderStatus:
        return ProviderStatus.READY if self._loaded else ProviderStatus.UNINITIALIZED

    def load(self, _spec: ModelSpec, *, model_path: Path | None = None) -> None:
        _ = model_path
        self._loaded = True

    def unload(self) -> None:
        self._loaded = False

    def cancel(self) -> None:
        return None

    def memory_report(self) -> ProviderMemoryReport:
        return ProviderMemoryReport(backend="mlx", active_memory_mb=850.0, peak_memory_mb=950.0)

    def stream_generate(
        self,
        _request: GenerationRequest,
        *,
        cancel_event: threading.Event | None = None,
    ):
        _ = cancel_event
        yield StreamChunk(text=self._reply, token_count=4)
        return GenerationResponse(
            text=self._reply,
            model_id="qwen2.5-1.5b-4bit",
            tokens_generated=4,
            tokens_per_sec=45.0,
        )


@pytest.mark.unit
def test_activation_config_fail_closed_and_opt_in_roundtrip(tmp_path: Path) -> None:
    cfg = load_config(
        env={"PRIME_DATA_DIR": str(tmp_path / "d"), "PRIME_LOG_DIR": str(tmp_path / "l")}
    )
    assert cfg.activation.always_on_opted_in is False
    assert cfg.activation.wake_word_enabled is False
    assert cfg.activation.background_mic_enabled is False
    assert cfg.activation.privacy_muted is False
    assert cfg.activation.launch_at_login_enabled is False

    # Rejects enabling wake or background mic without explicit always_on_opted_in=True
    with pytest.raises(ConfigError):
        ActivationConfig(
            wake_word_enabled=True, background_mic_enabled=True, always_on_opted_in=False
        )
    with pytest.raises(ConfigError):
        ActivationConfig(always_on_opted_in=True, background_mic_enabled=True)

    valid = ActivationConfig(
        always_on_opted_in=True,
        wake_word_enabled=True,
        background_mic_enabled=True,
        wake_threshold=0.22,
        vad_silence_s=1.4,
    )
    assert valid.wake_word_enabled is True

    # TOML save & reload preserves explicit opt-in safely
    cfg_path = tmp_path / "d" / "config.toml"
    full_cfg = load_config(
        env={"PRIME_DATA_DIR": str(tmp_path / "d"), "PRIME_LOG_DIR": str(tmp_path / "l")}
    )
    app = PrimeApp(full_cfg, platform_override="darwin")
    app.bootstrap()
    try:
        app.update_settings(
            always_on_opted_in=True,
            wake_word_enabled=True,
            background_mic_enabled=True,
            wake_threshold=0.24,
            vad_silence_s=1.5,
            persist=True,
        )
        reloaded = load_config(config_path=cfg_path, env={})
        assert reloaded.activation.always_on_opted_in is True
        assert reloaded.activation.wake_word_enabled is True
        assert reloaded.activation.background_mic_enabled is True
        assert reloaded.activation.wake_threshold == pytest.approx(0.24)
        assert reloaded.activation.vad_silence_s == pytest.approx(1.5)
    finally:
        app.shutdown()


@pytest.mark.unit
def test_wake_registry_path_safety_and_sustained_speech_clap_rejection(tmp_path: Path) -> None:
    reg = WakeModelRegistry(tmp_path / "wake")
    assert reg.is_ready() is False
    with pytest.raises(WakeModelSecurityError):
        reg.get_spec("unapproved-wake-model")
    with pytest.raises(WakeModelSecurityError):
        reg.resolve_file("silero-vad-v4", "../escape.onnx")

    # Sustained continuous loud frames (< 0.25s without decay) must NOT false-trigger
    detector = DoubleClapDetector(DoubleClapConfig(rms_threshold=0.06, min_interval_s=0.1))
    loud = np.full(1024, 0.25, dtype=np.float32)
    triggered_on_sustained = [
        detector.process_chunk(loud, timestamp=1.0 + (i * 0.064)) for i in range(6)
    ]
    assert any(triggered_on_sustained) is False

    # Crisp double-clap with quiet gap between claps DOES trigger
    quiet = np.full(1024, 0.004, dtype=np.float32)
    detector.reset()
    assert detector.process_chunk(loud, timestamp=2.0) is False
    assert detector.process_chunk(quiet, timestamp=2.08) is False
    assert detector.process_chunk(loud, timestamp=2.35) is True


@pytest.mark.unit
def test_audio_monitor_hub_standby_endpointing_mute_and_disconnect_recovery(
    tmp_path: Path,
) -> None:
    wakes: list[WakeDetectionResult] = []
    utterances: list[np.ndarray] = []
    device_losses: list[str] = []
    dev_present = {"ok": True}
    streams: list[_FakeStream] = []

    class _MockWake:
        is_loaded = True

        def accept_samples(
            self, samples: np.ndarray, *, sample_rate: int = 16000
        ) -> WakeDetectionResult:
            _ = sample_rate
            if float(np.max(np.abs(samples))) > 0.4:
                return WakeDetectionResult(detected=True, phrase="HEY PRIME", latency_ms=12.0)
            return WakeDetectionResult(detected=False)

        def reset(self) -> None:
            return None

        def unload(self) -> None:
            return None

    hub = AudioMonitorHub(
        MonitorHubConfig(
            silence_endpoint_seconds=0.4,
            max_utterance_seconds=5.0,
            refractory_seconds=1.5,
        ),
        wake_engine=_MockWake(),  # type: ignore[arg-type]
        stream_factory=lambda **kw: streams.append(_FakeStream(**kw)) or streams[-1],
        device_checker=lambda: dev_present["ok"],
        on_wake=wakes.append,
        on_utterance_ready=utterances.append,
        on_device_lost=device_losses.append,
    )

    hub.set_triggers(wake_enabled=True, double_clap_enabled=True, privacy_muted=False)
    assert hub.start_standby() == HubMode.STANDBY
    assert hub.is_stream_active is True

    # Wake peak triggers once; immediate duplicate frame inside refractory window is ignored
    wake_frame = np.full(512, 0.5, dtype=np.float32)
    hub.push_test_chunk(wake_frame, timestamp=10.0)
    hub.push_test_chunk(wake_frame, timestamp=10.1)
    assert len(wakes) == 1

    # Hands-free capture collects speech then endpoints cleanly after silence gap
    hub.begin_handsfree_capture(seed_preroll_s=0.0)
    assert hub.mode == HubMode.LISTENING_HANDSFREE
    hub.push_test_chunk(np.full(512, 0.1, dtype=np.float32), timestamp=10.2)
    hub.push_test_chunk(np.full(512, 0.001, dtype=np.float32), timestamp=10.4)
    hub.push_test_chunk(np.full(512, 0.001, dtype=np.float32), timestamp=10.7)
    assert len(utterances) == 1
    assert utterances[0].size > 0
    assert hub.mode == HubMode.STANDBY
    assert list(tmp_path.iterdir()) == []

    # Manual privacy mute tears down InputStream immediately
    hub.set_triggers(privacy_muted=True)
    assert hub.mode == HubMode.SUSPENDED_MUTED
    assert hub.is_stream_active is False
    assert streams[0].stopped and streams[0].closed

    # Device disconnect transitions to MIC_UNAVAILABLE and reconnect recovers
    hub.set_triggers(privacy_muted=False)
    dev_present["ok"] = False
    assert hub.start_standby() == HubMode.MIC_UNAVAILABLE
    dev_present["ok"] = True
    assert hub.start_standby() == HubMode.STANDBY


@pytest.mark.unit
def test_prime_app_always_on_lifecycle_barge_in_revocation_and_idle_unload(
    tmp_path: Path,
) -> None:
    cfg = load_config(
        env={
            "PRIME_DATA_DIR": str(tmp_path / "d"),
            "PRIME_LOG_DIR": str(tmp_path / "l"),
            "PRIME_ENVIRONMENT": "test",
        }
    )
    perm_state = {"val": PermissionState.GRANTED}
    dev_present = {"ok": True}
    fake_stt = _FakeSTT("কাজ শুরু করো")
    fake_tts = _FakeTTS()
    fake_llm = _FakeLLM("হ্যাঁ রাফি, শুরু করছি।")

    app = PrimeApp(cfg, llm_provider=fake_llm, platform_override="darwin")
    app.runtime._state = RuntimeState.READY
    app.voice = VoiceCoordinator(
        cfg.voice,
        STTModelRegistry(tmp_path / "stt"),
        activation_config=ActivationConfig(
            always_on_opted_in=True,
            wake_word_enabled=True,
            background_mic_enabled=True,
        ),
        stt_provider=fake_stt,  # type: ignore[arg-type]
        tts_provider=fake_tts,  # type: ignore[arg-type]
        wake_engine=SherpaWakeWordEngine(),
        permission_checker=lambda: perm_state["val"],
        capture_factory=lambda **kw: AudioCaptureSession(
            AudioCaptureConfig(),
            stream_factory=lambda **skw: _FakeStream(**skw),
            on_level=kw.get("on_level"),
        ),
        hub_stream_factory=lambda **skw: _FakeStream(**skw),
        device_checker=lambda: dev_present["ok"],
    )
    app.voice._wake._kws = object()
    app.voice._wake._stream = object()
    app.bootstrap()

    try:
        # 1. Start Standby cleanly
        assert app.start_always_on_standby(allow_prompt=False) == HubMode.STANDBY
        assert app.state == AssistantState.STANDBY

        # 2. Simulate speaking + wake-word barge-in
        app.speak_reply("Long spoken sentence", force=True)
        assert app.state == AssistantState.SPEAKING
        assert fake_tts.is_speaking is True

        app.trigger_handsfree_listening()
        assert fake_tts.stopped_count == 1
        assert app.state == AssistantState.LISTENING

        # 3. Transcribe Bangla utterance -> LLM -> Speak -> returns to STANDBY
        stt_res = app.transcribe_handsfree_audio(np.full(1600, 0.1, dtype=np.float32))
        assert stt_res.text == "কাজ শুরু করো"
        assert app.state == AssistantState.STANDBY

        reply = app.submit_text_message(stt_res.text)
        assert reply.assistant_text == "হ্যাঁ রাফি, শুরু করছি।"
        assert app.state == AssistantState.STANDBY

        # 4. Permission revocation stops standby stream immediately
        perm_state["val"] = PermissionState.DENIED
        hk = app.tick_housekeeping(now=app._last_activity_ts + 5.0)
        assert hk["health"] == "permission_denied"
        assert app.state == AssistantState.PERMISSION_DENIED
        assert app.voice.monitor_hub.is_stream_active is False

        # 5. Re-grant permission and test idle model memory unload
        perm_state["val"] = PermissionState.GRANTED
        assert app.start_always_on_standby(allow_prompt=False) == HubMode.STANDBY
        hk2 = app.tick_housekeeping(now=app._last_activity_ts + 400.0)
        assert hk2["unloaded_llm"] is True
        assert hk2["unloaded_stt"] is True
        assert app.runtime.is_ready is False
        assert app.voice.stt_provider.is_loaded is False
    finally:
        app.shutdown()


@pytest.mark.unit
def test_launch_agent_plist_validation_approval_and_uninstall(tmp_path: Path) -> None:
    plist_file = tmp_path / "LaunchAgents" / "com.mrhrafi3.prime.plist"
    calls: list[list[str]] = []

    def _runner(args, timeout: float):
        _ = timeout
        cmd = list(args)
        calls.append(cmd)
        if Path(cmd[0]).name == "plutil":
            return subprocess.run(cmd, capture_output=True, text=True, check=False)
        if "print" in cmd and plist_file.exists():
            return subprocess.CompletedProcess(cmd, 0, "state = running\npid = 4242\n", "")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    class _DenyConfirm:
        def request_confirmation(self, _req: ActionRequest) -> bool:
            return False

    mgr = LaunchAgentManager(
        plist_path=plist_file,
        log_dir=tmp_path / "Logs",
        runner=_runner,
    )

    # Fails closed without approval
    with pytest.raises(ConfirmationRequiredError):
        mgr.install_and_bootstrap(user_approved=False)
    with pytest.raises(ActionDeniedError):
        mgr.install_and_bootstrap(user_approved=False, confirmation_handler=_DenyConfirm())

    # Writes valid macOS XML plist verified by real /usr/bin/plutil -lint
    st = mgr.install_and_bootstrap(user_approved=True, bootstrap_now=True)
    assert plist_file.is_file()
    assert st.installed is True
    assert st.running is True
    assert st.pid == 4242
    ok, msg = mgr.validate_plist_file()
    assert ok is True, msg
    content = plist_file.read_text(encoding="utf-8")
    assert "<key>LimitLoadToSessionType</key>" in content
    assert "<string>Aqua</string>" in content
    assert "<key>SuccessfulExit</key>" in content
    assert "<false/>" in content
    assert "--tray" in content
    assert any("bootstrap" in c for c in calls)

    # Cleanly boots out and removes plist
    removed = mgr.disable_and_uninstall()
    assert plist_file.exists() is False
    assert removed.installed is False
    assert any("bootout" in c for c in calls)


@pytest.mark.integration
def test_real_offline_sherpa_hey_prime_and_silero_vad_if_installed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify real local KWS ('Hey PRIME') & Silero VAD v4 offline when weights exist."""
    cfg = load_config()
    reg = WakeModelRegistry(cfg.storage.wake_models_dir)
    if not reg.is_ready():
        pytest.skip("Optional wake models not installed locally")

    assert reg.verify_checksums("silero-vad-v4") is True
    assert reg.verify_checksums("sherpa-kws-gigaspeech-3.3m") is True

    monkeypatch.setattr(
        socket,
        "create_connection",
        lambda *_a, **_kw: (_ for _ in ()).throw(AssertionError("Network call blocked")),
    )

    kws = SherpaWakeWordEngine(wake_phrase="Hey PRIME", boost_score=2.0, trigger_threshold=0.20)
    vad = SileroVADDetector(threshold=0.5, min_silence_s=0.6)
    kws.load(reg)
    vad.load(reg)

    tmp = Path(tempfile.mkdtemp(prefix="prime_kw_test_"))
    try:

        def _synth(voice: str, text: str, tag: str) -> np.ndarray:
            aiff, wav = tmp / f"{tag}.aiff", tmp / f"{tag}.wav"
            subprocess.run(["say", "-v", voice, "-o", str(aiff), text], check=True)
            subprocess.run(
                [
                    "afconvert",
                    "-f",
                    "WAVE",
                    "-d",
                    "LEI16@16000",
                    "-c",
                    "1",
                    str(aiff),
                    str(wav),
                ],
                check=True,
            )
            with wave.open(str(wav), "rb") as wf:
                arr = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
            pcm = arr.astype(np.float32) / 32768.0
            return np.concatenate([pcm, np.zeros(12800, dtype=np.float32)])

        pos_pcm = _synth("Daniel", "Hey PRIME, check status.", "pos")
        neg_pcm = _synth("Daniel", "That was a prime example of software.", "neg")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    try:
        kws.reset()
        detected = False
        for idx in range(0, pos_pcm.size, 512):
            chunk = pos_pcm[idx : idx + 512]
            vad.process_samples(chunk)
            res = kws.accept_samples(chunk)
            if res.detected:
                detected = True
                assert res.latency_ms < 350.0
                break
        if not detected:
            detected = kws.flush().detected
        assert detected is True

        kws.reset()
        vad.reset()
        neg_detected = False
        for idx in range(0, neg_pcm.size, 512):
            chunk = neg_pcm[idx : idx + 512]
            if kws.accept_samples(chunk).detected:
                neg_detected = True
        assert neg_detected is False
    finally:
        vad.unload()
        kws.unload()

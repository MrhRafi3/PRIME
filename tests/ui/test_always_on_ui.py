"""Phase 06 UI bridge, single-instance guard, and QML integration tests (hardware-safe)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from prime.config import ActivationConfig, LanguageMode, MemoryProfile, load_config
from prime.core import AssistantState, PrimeApp
from prime.security.tiers import PermissionState
from prime.ui.bridge import PrimeUIBridge
from prime.ui.single_instance import SingleInstanceGuard
from prime.voice.audio_capture import AudioCaptureConfig, AudioCaptureSession
from prime.voice.contracts import SpeechLanguage, STTResult
from prime.voice.monitor_hub import HubMode
from prime.voice.service import VoiceCoordinator
from prime.voice.stt.registry import STTModelRegistry


def _get_qt_app() -> QGuiApplication:
    existing = QGuiApplication.instance()
    if existing is not None:
        return existing
    app = QGuiApplication(["prime-alwayson-ui-test"])
    QQuickStyle.setStyle("Basic")
    return app


class _FakeStream:
    def start(self) -> None:
        return None

    def stop(self) -> None:
        return None

    def close(self) -> None:
        return None


class _MockSTT:
    is_loaded = True

    def load(self, _slug: str, _path: Path) -> None:
        return None

    def unload(self) -> None:
        return None

    def cancel(self) -> None:
        return None

    def transcribe_array(self, samples: np.ndarray, **kw: Any) -> STTResult:
        _ = (samples, kw)
        return STTResult(text="Hey PRIME worked offline", language=SpeechLanguage.ENGLISH)


@pytest.mark.ui
def test_single_instance_guard_blocks_duplicate_and_forwards_ipc(tmp_path: Path) -> None:
    qt_app = _get_qt_app()
    received: list[str] = []

    primary = SingleInstanceGuard(
        tmp_path,
        server_name="prime_test_instance",
        on_command=received.append,
    )
    secondary = SingleInstanceGuard(
        tmp_path,
        server_name="prime_test_instance",
    )

    assert primary.acquire_or_notify_existing("SHOW") is True
    try:
        assert secondary.acquire_or_notify_existing("SHOW") is False
        qt_app.processEvents()
        assert "SHOW" in received
    finally:
        secondary.release()
        primary.release()


@pytest.mark.ui
def test_phase06_qml_loads_zero_warnings_and_standby_mute_controls(tmp_path: Path) -> None:
    qt_app = _get_qt_app()
    cfg = load_config(
        env={
            "PRIME_DATA_DIR": str(tmp_path / "data"),
            "PRIME_LOG_DIR": str(tmp_path / "logs"),
            "PRIME_ENVIRONMENT": "test",
        }
    )
    app = PrimeApp(cfg, platform_override="darwin")
    app.voice = VoiceCoordinator(
        cfg.voice,
        STTModelRegistry(tmp_path / "stt"),
        activation_config=ActivationConfig(
            always_on_opted_in=True,
            wake_word_enabled=True,
            background_mic_enabled=True,
        ),
        stt_provider=_MockSTT(),  # type: ignore[arg-type]
        permission_checker=lambda: PermissionState.GRANTED,
        capture_factory=lambda **kw: AudioCaptureSession(
            AudioCaptureConfig(),
            stream_factory=lambda **skw: _FakeStream(),
            on_level=kw.get("on_level"),
        ),
        hub_stream_factory=lambda **skw: _FakeStream(),
        device_checker=lambda: True,
    )
    app.voice._wake._kws = object()
    app.voice._wake._stream = object()
    app.bootstrap()
    bridge = PrimeUIBridge(app, start_timers=False)

    engine = QQmlApplicationEngine()
    warnings: list[str] = []
    engine.warnings.connect(lambda errs: warnings.extend(e.toString() for e in errs))
    engine.rootContext().setContextProperty("primeBridge", bridge)

    qml_path = Path(__file__).resolve().parents[2] / "src" / "prime" / "ui" / "qml" / "Main.qml"
    engine.load(QUrl.fromLocalFile(str(qml_path)))
    qt_app.processEvents()

    try:
        assert len(engine.rootObjects()) == 1
        assert warnings == []

        # Toggle Always-On Standby on -> updates HUD properties cleanly
        bridge.toggleAlwaysOnStandby()
        assert bridge.standbyMonitoring is True
        assert app.voice.monitor_hub.mode == HubMode.STANDBY
        assert bridge.assistantState == AssistantState.STANDBY.value
        assert bridge.assistantStateLabel == "STANDBY"

        # Toggle Privacy Mute -> stops stream & updates HUD immediately
        bridge.togglePrivacyMute()
        assert bridge.privacyMuted is True
        assert bridge.standbyMonitoring is False
        assert bridge.assistantState == AssistantState.SUSPENDED.value
        assert bridge.assistantStateLabel == "MIC MUTED"

        # Unmute restores Standby seamlessly
        bridge.togglePrivacyMute()
        assert bridge.privacyMuted is False
        assert bridge.standbyMonitoring is True

        # Save Phase 06 settings without touching system LaunchAgent
        bridge.savePhase06Preferences(
            LanguageMode.BANGLA_ENGLISH.value,
            MemoryProfile.ECO.value,
            True,
            "qwen2.5-1.5b-4bit",
            "whisper-small-q5_1",
            True,
            "Daniel",
            0.55,
            0.85,
            True,
            0.25,
            120,
            False,
        )
        assert bridge.alwaysOnOptedIn is True
        assert bridge.wakeThreshold == pytest.approx(0.25)
        assert bridge.idleUnloadSeconds == 120
        assert bridge.launchAtLoginEnabled is False
    finally:
        for obj in engine.rootObjects():
            obj.close()
        qt_app.processEvents()
        del engine
        bridge.shutdown()
        app.shutdown()

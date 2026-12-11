"""Offline voice pipeline contracts covering PTT, Double-Clap, and Always-On wake."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

import numpy as np


class VoicePipelineError(RuntimeError):
    """Raised when an unconfigured or disallowed voice operation is invoked."""


class ActivationStatus(StrEnum):
    """Availability status for activation triggers."""

    CONFIGURED_UNAVAILABLE = "configured_unavailable"
    READY = "ready"
    DISABLED = "disabled"
    ACTIVE = "active"
    MUTED = "muted"


@dataclass(frozen=True, slots=True)
class ActivationSnapshot:
    """UI-facing state for push-to-talk, double-clap, and wake-word triggers."""

    push_to_talk_pressed: bool
    push_to_talk_status: ActivationStatus
    double_clap_enabled: bool
    double_clap_status: ActivationStatus
    microphone_permission_requested: bool = False
    wake_word_enabled: bool = False
    wake_word_status: ActivationStatus = ActivationStatus.DISABLED
    background_mic_enabled: bool = False
    privacy_muted: bool = False


class SpeechLanguage(StrEnum):
    BANGLA = "bn"
    ENGLISH = "en"
    AUTO_BN_EN = "bn-en"


@dataclass(frozen=True, slots=True)
class AudioPolicy:
    """Privacy policy ensuring zero silent mic activation or audio persistence."""

    push_to_talk_enabled: bool = True
    double_clap_enabled: bool = False
    always_on_opted_in: bool = False
    wake_word_enabled: bool = False
    background_recording_allowed: bool = False
    privacy_muted: bool = False
    log_raw_audio: bool = False


@dataclass(frozen=True, slots=True)
class STTResult:
    text: str
    language: SpeechLanguage
    confidence: float = 0.0
    duration_ms: int = 0


@dataclass(frozen=True, slots=True)
class WakeDetectionResult:
    detected: bool
    phrase: str = ""
    latency_ms: float = 0.0


class WakeWordEngine(Protocol):
    """Offline wake-word spotting contract."""

    @property
    def is_loaded(self) -> bool:
        """Return True when local wake-word assets are loaded in memory."""

    def accept_samples(
        self, samples: np.ndarray, *, sample_rate: int = 16000
    ) -> WakeDetectionResult:
        """Process a bounded mono float32 frame strictly in RAM."""

    def reset(self) -> None:
        """Clear decoder stream state between activations."""

    def unload(self) -> None:
        """Release model memory cleanly."""


class STTProvider(Protocol):
    """Offline Speech-to-Text contract (whisper.cpp)."""

    def transcribe_pcm(self, pcm_bytes: bytes, *, sample_rate: int = 16000) -> STTResult:
        """Transcribe bounded PCM audio locally."""


class TTSProvider(Protocol):
    """Offline Text-to-Speech contract (AVSpeechSynthesizer)."""

    def synthesize_to_pcm(self, text: str, *, language: SpeechLanguage) -> bytes:
        """Synthesize local speech audio without network calls."""

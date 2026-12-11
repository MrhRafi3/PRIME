"""Offline wake-word and voice activity detection modules."""

from prime.voice.wake.registry import (
    APPROVED_WAKE_MODELS,
    ApprovedWakePackage,
    WakeModelRegistry,
    WakeModelSecurityError,
)
from prime.voice.wake.sherpa_provider import SherpaWakeWordEngine, SileroVADDetector

__all__ = [
    "APPROVED_WAKE_MODELS",
    "ApprovedWakePackage",
    "SherpaWakeWordEngine",
    "SileroVADDetector",
    "WakeModelRegistry",
    "WakeModelSecurityError",
]

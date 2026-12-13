"""Voice subsystem (offline STT, TTS, PTT, Double-Clap, Wake-Word, VAD, Standby Hub)."""

from prime.voice.audio_capture import (
    AudioCaptureConfig,
    AudioCaptureSession,
    compute_rms,
    is_silent,
)
from prime.voice.contracts import (
    ActivationSnapshot,
    ActivationStatus,
    AudioPolicy,
    SpeechLanguage,
    STTProvider,
    STTResult,
    TTSProvider,
    VoicePipelineError,
    WakeDetectionResult,
    WakeWordEngine,
)
from prime.voice.double_clap import DoubleClapConfig, DoubleClapDetector, DoubleClapMonitor
from prime.voice.monitor_hub import AudioMonitorHub, HubMode, MonitorHubConfig
from prime.voice.permissions import check_microphone_permission, request_microphone_permission
from prime.voice.service import VoiceCoordinator, VoiceStatusSnapshot
from prime.voice.stt import (
    APPROVED_STT_MODELS,
    ApprovedSTTModel,
    STTModelRegistry,
    STTModelSecurityError,
    WhisperCppSTTProvider,
)
from prime.voice.tts import (
    AVSpeechTTSProvider,
    KokoroTTSProvider,
    LocalVoiceInfo,
    TTSManager,
)
from prime.voice.wake import (
    APPROVED_WAKE_MODELS,
    ApprovedWakePackage,
    SherpaWakeWordEngine,
    SileroVADDetector,
    WakeModelRegistry,
    WakeModelSecurityError,
)

__all__ = [
    "APPROVED_STT_MODELS",
    "APPROVED_WAKE_MODELS",
    "AVSpeechTTSProvider",
    "ActivationSnapshot",
    "ActivationStatus",
    "ApprovedSTTModel",
    "ApprovedWakePackage",
    "AudioCaptureConfig",
    "AudioCaptureSession",
    "AudioMonitorHub",
    "AudioPolicy",
    "DoubleClapConfig",
    "DoubleClapDetector",
    "DoubleClapMonitor",
    "HubMode",
    "KokoroTTSProvider",
    "LocalVoiceInfo",
    "MonitorHubConfig",
    "STTModelRegistry",
    "STTModelSecurityError",
    "STTProvider",
    "STTResult",
    "SherpaWakeWordEngine",
    "SileroVADDetector",
    "SpeechLanguage",
    "TTSManager",
    "TTSProvider",
    "VoiceCoordinator",
    "VoicePipelineError",
    "VoiceStatusSnapshot",
    "WakeDetectionResult",
    "WakeModelRegistry",
    "WakeModelSecurityError",
    "WakeWordEngine",
    "WhisperCppSTTProvider",
    "check_microphone_permission",
    "compute_rms",
    "is_silent",
    "request_microphone_permission",
]

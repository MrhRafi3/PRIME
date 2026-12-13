"""Offline English Text-to-Speech providers (Kokoro-82M + macOS AVSpeech)."""

from prime.voice.tts.avspeech_provider import AVSpeechTTSProvider, LocalVoiceInfo
from prime.voice.tts.kokoro_provider import KOKORO_VOICES, KokoroTTSProvider, KokoroVoiceSpec
from prime.voice.tts.manager import TTSEngineInfo, TTSManager, TTSVoiceOption

__all__ = [
    "KOKORO_VOICES",
    "AVSpeechTTSProvider",
    "KokoroTTSProvider",
    "KokoroVoiceSpec",
    "LocalVoiceInfo",
    "TTSEngineInfo",
    "TTSManager",
    "TTSVoiceOption",
]

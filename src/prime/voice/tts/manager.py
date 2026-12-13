"""Independent English TTS lifecycle manager (Kokoro-82M neural + macOS AVSpeech)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from prime.config.settings import VoiceConfig
from prime.voice.tts.avspeech_provider import AVSpeechTTSProvider
from prime.voice.tts.kokoro_provider import KokoroTTSProvider


@dataclass(frozen=True, slots=True)
class TTSEngineInfo:
    engine_id: str
    display_name: str
    available: bool


@dataclass(frozen=True, slots=True)
class TTSVoiceOption:
    voice_id: str
    display_name: str
    gender: str
    accent: str


class TTSManager:
    """Manages independent English TTS engines with lazy loading and idle unload."""

    def __init__(
        self,
        tts_dir: Path,
        config: VoiceConfig,
        *,
        kokoro: KokoroTTSProvider | None = None,
        avspeech: AVSpeechTTSProvider | None = None,
    ) -> None:
        self._tts_dir = tts_dir
        self._config = config
        self._kokoro = kokoro or KokoroTTSProvider()
        self._avspeech = avspeech or AVSpeechTTSProvider(
            voice=config.tts_voice,
            gender=config.tts_gender,
            speed=config.tts_speed,
            volume=config.tts_volume,
        )

    @property
    def is_speaking(self) -> bool:
        return self._kokoro.is_speaking or self._avspeech.is_speaking

    @property
    def is_kokoro_installed(self) -> bool:
        return KokoroTTSProvider.is_installed(self._tts_dir)

    @property
    def is_kokoro_loaded(self) -> bool:
        return self._kokoro.is_loaded

    @property
    def active_engine(self) -> str:
        if self._config.tts_engine == "kokoro" and self.is_kokoro_installed:
            return "kokoro"
        return "avspeech"

    def configure(self, config: VoiceConfig) -> None:
        prev_engine = self._config.tts_engine
        self._config = config
        self._avspeech.configure(
            voice=config.tts_voice,
            gender=config.tts_gender,
            speed=config.tts_speed,
            volume=config.tts_volume,
        )
        if prev_engine == "kokoro" and config.tts_engine != "kokoro" and self._kokoro.is_loaded:
            self._kokoro.unload()

    def available_engines(self) -> tuple[TTSEngineInfo, ...]:
        return (
            TTSEngineInfo(
                engine_id="kokoro",
                display_name="Kokoro-82M (Neural)",
                available=self.is_kokoro_installed,
            ),
            TTSEngineInfo(
                engine_id="avspeech",
                display_name="macOS AVSpeech",
                available=True,
            ),
        )

    def list_voices(
        self, *, engine: str | None = None, gender: str | None = None
    ) -> tuple[TTSVoiceOption, ...]:
        target_engine = (engine or self.active_engine).strip().lower()
        target_gender = (gender or self._config.tts_gender).strip().lower()
        if target_engine == "kokoro" and self.is_kokoro_installed:
            return tuple(
                TTSVoiceOption(
                    voice_id=v.voice_id,
                    display_name=v.display_name,
                    gender=v.gender,
                    accent=v.accent,
                )
                for v in self._kokoro.list_voices(gender=target_gender)
            )
        try:
            av_voices = self._avspeech.list_voices(gender=target_gender)
        except Exception:
            av_voices = ()
        return tuple(
            TTSVoiceOption(
                voice_id=v.name,
                display_name=f"{v.name} ({v.language})",
                gender=v.gender,
                accent=v.language,
            )
            for v in av_voices
        )

    def default_voice_for(self, engine: str, gender: str) -> str:
        voices = self.list_voices(engine=engine, gender=gender)
        if voices:
            return voices[0].voice_id
        if engine == "kokoro":
            return "am_michael" if gender == "male" else "af_bella"
        return "Daniel" if gender == "male" else "Samantha"

    def speak(
        self,
        text: str,
        *,
        on_finished: Callable[[], None] | None = None,
        blocking: bool = False,
    ) -> bool:
        if not self._config.tts_enabled:
            if on_finished is not None:
                on_finished()
            return False

        engine = self.active_engine
        voice_id = self._config.tts_voice
        valid_ids = {
            v.voice_id
            for v in self.list_voices(engine=engine, gender=self._config.tts_gender)
        }
        if valid_ids and voice_id not in valid_ids:
            voice_id = self.default_voice_for(engine, self._config.tts_gender)

        if engine == "kokoro":
            return self._kokoro.speak(
                text,
                tts_dir=self._tts_dir,
                voice_id=voice_id,
                speed=self._config.tts_speed,
                volume=self._config.tts_volume,
                on_finished=on_finished,
                blocking=blocking,
            )
        return self._avspeech.speak(
            text,
            voice_id=voice_id,
            gender=self._config.tts_gender,
            speed=self._config.tts_speed,
            volume=self._config.tts_volume,
            on_finished=on_finished,
            blocking=blocking,
        )

    def preview_voice(
        self,
        *,
        on_finished: Callable[[], None] | None = None,
        blocking: bool = False,
    ) -> bool:
        sample = "Hello, I am PRIME, running privately on your Mac."
        return self.speak(sample, on_finished=on_finished, blocking=blocking)

    def stop(self) -> None:
        self._kokoro.stop()
        self._avspeech.stop()

    def unload(self) -> None:
        self.stop()
        if self._kokoro.is_loaded:
            self._kokoro.unload()

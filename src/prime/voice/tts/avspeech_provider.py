"""Offline macOS English Text-to-Speech via AVFAudio AVSpeechSynthesizer."""

from __future__ import annotations

import contextlib
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from prime.voice.contracts import SpeechLanguage, VoicePipelineError
from prime.voice.tts.kokoro_provider import sanitize_speech_text

_KNOWN_MALE_NAMES = frozenset({
    "daniel",
    "rishi",
    "reed",
    "fred",
    "aaron",
    "arthur",
    "gordon",
    "oliver",
    "eddy",
    "rocko",
    "grandpa",
    "albert",
})
_KNOWN_FEMALE_NAMES = frozenset({
    "samantha",
    "karen",
    "moira",
    "tessa",
    "martha",
    "catherine",
    "shelley",
    "sandy",
    "flo",
    "nicky",
    "grandma",
})
_NOVELTY_VOICES = frozenset({
    "bad news",
    "bahh",
    "bells",
    "boing",
    "bubbles",
    "cellos",
    "good news",
    "jester",
    "organ",
    "superstar",
    "trinoids",
    "whisper",
    "wobble",
    "zarvox",
})


@dataclass(frozen=True, slots=True)
class LocalVoiceInfo:
    name: str
    identifier: str
    language: str
    gender: str = "female"


def _classify_gender(name: str) -> str | None:
    low = name.strip().lower()
    if low in _NOVELTY_VOICES:
        return None
    if low in _KNOWN_MALE_NAMES:
        return "male"
    if low in _KNOWN_FEMALE_NAMES:
        return "female"
    return None


class AVSpeechTTSProvider:
    """100% offline macOS AVSpeechSynthesizer provider with dynamic English voice discovery."""

    def __init__(
        self,
        *,
        voice: str = "Daniel",
        gender: str = "male",
        speed: float = 1.0,
        volume: float = 0.9,
    ) -> None:
        self._voice = voice
        norm_gender = gender.strip().lower()
        self._gender = norm_gender if norm_gender in {"male", "female"} else "male"
        self._speed = max(0.5, min(2.0, float(speed)))
        self._volume = max(0.0, min(1.0, float(volume)))
        self._lock = threading.RLock()
        self._synth = None
        self._speaking = False
        self._stop_event = threading.Event()
        self._speak_thread: threading.Thread | None = None

    @property
    def is_speaking(self) -> bool:
        return self._speaking

    @property
    def english_voice(self) -> str:
        return self._voice

    @property
    def speed(self) -> float:
        return self._speed

    @property
    def volume(self) -> float:
        return self._volume

    def configure(
        self,
        *,
        voice: str | None = None,
        gender: str | None = None,
        speed: float | None = None,
        volume: float | None = None,
    ) -> None:
        if voice is not None and voice.strip():
            self._voice = voice.strip()
        if gender is not None and gender.strip().lower() in {"male", "female"}:
            self._gender = gender.strip().lower()
        if speed is not None:
            self._speed = max(0.5, min(2.0, float(speed)))
        if volume is not None:
            self._volume = max(0.0, min(1.0, float(volume)))

    def list_voices(self, *, gender: str | None = None) -> tuple[LocalVoiceInfo, ...]:
        """Dynamically inspect installed English AVSpeechSynthesisVoice entries offline."""
        try:
            import AVFAudio
        except Exception as exc:
            raise VoicePipelineError(f"AVFAudio unavailable: {exc}") from exc

        target_gender = gender.strip().lower() if gender else None
        seen_names: set[str] = set()
        voices: list[LocalVoiceInfo] = []
        for voice in AVFAudio.AVSpeechSynthesisVoice.speechVoices():
            lang = str(voice.language())
            if not lang.lower().startswith("en"):
                continue
            name = str(voice.name()).strip()
            detected_gender = _classify_gender(name)
            if detected_gender is None:
                continue
            if target_gender is not None and detected_gender != target_gender:
                continue
            dedup_key = f"{name.lower()}::{lang.lower()}"
            if dedup_key in seen_names:
                continue
            seen_names.add(dedup_key)
            voices.append(
                LocalVoiceInfo(
                    name=name,
                    identifier=str(voice.identifier()),
                    language=lang,
                    gender=detected_gender,
                )
            )
        voices.sort(key=lambda v: (v.language != "en-US", v.language != "en-GB", v.name))
        return tuple(voices)

    def _resolve_voice(self, voice_name: str, gender: str):
        import AVFAudio

        all_voices = [
            v
            for v in AVFAudio.AVSpeechSynthesisVoice.speechVoices()
            if str(v.language()).lower().startswith("en")
        ]
        if not all_voices:
            raise VoicePipelineError("No offline English AVSpeechSynthesisVoice voices available.")

        for v in all_voices:
            if str(v.name()).lower() == voice_name.lower():
                return v
        for v in all_voices:
            if _classify_gender(str(v.name())) == gender:
                return v
        return all_voices[0]

    def speak(
        self,
        text: str,
        *,
        voice_id: str | None = None,
        gender: str | None = None,
        speed: float | None = None,
        volume: float | None = None,
        language: SpeechLanguage = SpeechLanguage.ENGLISH,
        on_finished: Callable[[], None] | None = None,
        blocking: bool = False,
    ) -> bool:
        """Speak English text locally using AVSpeechSynthesizer without blocking UI thread."""
        _ = language
        clean = sanitize_speech_text(text)
        if not clean:
            if on_finished is not None:
                on_finished()
            return False

        self.stop()
        try:
            import AVFAudio
        except Exception as exc:
            raise VoicePipelineError(f"AVFAudio unavailable: {exc}") from exc

        target_voice = voice_id or self._voice
        target_gender = gender or self._gender
        target_speed = self._speed if speed is None else max(0.5, min(2.0, float(speed)))
        target_vol = self._volume if volume is None else max(0.0, min(1.0, float(volume)))

        with self._lock:
            if self._synth is None:
                self._synth = AVFAudio.AVSpeechSynthesizer.alloc().init()
            utterance = AVFAudio.AVSpeechUtterance.speechUtteranceWithString_(clean)
            resolved = self._resolve_voice(target_voice, target_gender)
            if resolved is not None:
                utterance.setVoice_(resolved)

            # Map 0.5..2.0 speed onto comfortable AVSpeech rate (0.35..0.68).
            norm = (target_speed - 0.5) / 1.5
            av_rate = 0.35 + norm * 0.33
            utterance.setRate_(av_rate)
            utterance.setVolume_(target_vol)

            self._stop_event.clear()
            self._speaking = True
            self._synth.speakUtterance_(utterance)

        def _wait_loop() -> None:
            try:
                while not self._stop_event.is_set():
                    synth = self._synth
                    if synth is None or not bool(synth.isSpeaking()):
                        break
                    time.sleep(0.05)
            finally:
                self._speaking = False
                if on_finished is not None:
                    on_finished()

        if blocking:
            _wait_loop()
        else:
            t = threading.Thread(target=_wait_loop, daemon=True)
            self._speak_thread = t
            t.start()
        return True

    def stop(self) -> None:
        """Immediately cancel ongoing local speech synthesis."""
        self._stop_event.set()
        with self._lock:
            if self._synth is not None and bool(self._synth.isSpeaking()):
                import AVFAudio

                with contextlib.suppress(Exception):
                    self._synth.stopSpeakingAtBoundary_(AVFAudio.AVSpeechBoundaryImmediate)
            self._speaking = False

    def synthesize_to_pcm(self, text: str, *, language: SpeechLanguage) -> bytes:
        """Protocol method: AVSpeechSynthesizer speaks directly via CoreAudio."""
        self.speak(text, language=language, blocking=True)
        return b""

"""Offline Kokoro-82M neural English TTS provider via sherpa-onnx + sounddevice."""

from __future__ import annotations

import contextlib
import gc
import re
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from prime.voice.contracts import VoicePipelineError

_MARKDOWN_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_CODE_FENCE_RE = re.compile(r"```[\s\S]*?```")
_MARKDOWN_SYNTAX_RE = re.compile(r"[`*_~>#]")


@dataclass(frozen=True, slots=True)
class KokoroVoiceSpec:
    voice_id: str
    display_name: str
    gender: str
    accent: str
    speaker_id: int


KOKORO_VOICES: tuple[KokoroVoiceSpec, ...] = (
    # Male voices
    KokoroVoiceSpec("am_michael", "Michael (US)", "male", "en-US", 6),
    KokoroVoiceSpec("am_adam", "Adam (US)", "male", "en-US", 5),
    KokoroVoiceSpec("bm_george", "George (UK)", "male", "en-GB", 9),
    KokoroVoiceSpec("bm_lewis", "Lewis (UK)", "male", "en-GB", 10),
    # Female voices
    KokoroVoiceSpec("af_bella", "Bella (US)", "female", "en-US", 1),
    KokoroVoiceSpec("af_sarah", "Sarah (US)", "female", "en-US", 3),
    KokoroVoiceSpec("af_sky", "Sky (US)", "female", "en-US", 4),
    KokoroVoiceSpec("af_nicole", "Nicole (US)", "female", "en-US", 2),
    KokoroVoiceSpec("bf_emma", "Emma (UK)", "female", "en-GB", 7),
    KokoroVoiceSpec("bf_isabella", "Isabella (UK)", "female", "en-GB", 8),
)

_VOICE_MAP: dict[str, KokoroVoiceSpec] = {v.voice_id: v for v in KOKORO_VOICES}


def sanitize_speech_text(text: str) -> str:
    """Strip markdown formatting so TTS reads clean natural English."""
    cleaned = _CODE_FENCE_RE.sub(" code snippet omitted. ", text)
    cleaned = _MARKDOWN_LINK_RE.sub(r"\1", cleaned)
    cleaned = _MARKDOWN_SYNTAX_RE.sub("", cleaned)
    return " ".join(cleaned.split()).strip()


class KokoroTTSProvider:
    """100% offline Kokoro-82M neural English TTS using sherpa-onnx CPU runtime."""

    MODEL_DIR_NAME = "kokoro-en-v0_19"

    def __init__(self, *, num_threads: int = 2) -> None:
        self._num_threads = max(1, min(4, int(num_threads)))
        self._lock = threading.RLock()
        self._tts: Any = None
        self._model_dir: Path | None = None
        self._speaking = False
        self._stop_event = threading.Event()
        self._speak_thread: threading.Thread | None = None

    @property
    def is_loaded(self) -> bool:
        return self._tts is not None

    @property
    def is_speaking(self) -> bool:
        return self._speaking

    @staticmethod
    def resolve_model_dir(tts_dir: Path) -> Path:
        return tts_dir / KokoroTTSProvider.MODEL_DIR_NAME

    @staticmethod
    def is_installed(tts_dir: Path) -> bool:
        model_dir = KokoroTTSProvider.resolve_model_dir(tts_dir)
        return (
            (model_dir / "model.onnx").is_file()
            and (model_dir / "voices.bin").is_file()
            and (model_dir / "tokens.txt").is_file()
            and (model_dir / "espeak-ng-data").is_dir()
        )

    @staticmethod
    def list_voices(*, gender: str | None = None) -> tuple[KokoroVoiceSpec, ...]:
        if gender is None:
            return KOKORO_VOICES
        target = gender.strip().lower()
        return tuple(v for v in KOKORO_VOICES if v.gender == target)

    def load(self, tts_dir: Path) -> None:
        model_dir = self.resolve_model_dir(tts_dir)
        if not self.is_installed(tts_dir):
            raise FileNotFoundError(
                f"Kokoro-82M weights missing under {model_dir!s}. Download required."
            )
        with self._lock:
            if self._tts is not None and self._model_dir == model_dir:
                return
            self.unload()
            import sherpa_onnx

            cfg = sherpa_onnx.OfflineTtsConfig(
                model=sherpa_onnx.OfflineTtsModelConfig(
                    kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(
                        model=str(model_dir / "model.onnx"),
                        voices=str(model_dir / "voices.bin"),
                        tokens=str(model_dir / "tokens.txt"),
                        data_dir=str(model_dir / "espeak-ng-data"),
                    ),
                    num_threads=self._num_threads,
                    provider="cpu",
                    debug=False,
                )
            )
            self._tts = sherpa_onnx.OfflineTts(cfg)
            self._model_dir = model_dir

    def unload(self) -> None:
        self.stop()
        with self._lock:
            self._tts = None
            self._model_dir = None
            gc.collect()

    def synthesize(
        self,
        text: str,
        *,
        voice_id: str = "am_michael",
        speed: float = 1.0,
    ) -> tuple[np.ndarray, int]:
        """Generate mono float32 PCM samples and sample rate strictly locally."""
        clean = sanitize_speech_text(text)
        if not clean:
            return (np.empty(0, dtype=np.float32), 24000)

        spec = _VOICE_MAP.get(voice_id, KOKORO_VOICES[0])
        clamped_speed = max(0.5, min(2.0, float(speed)))
        with self._lock:
            if self._tts is None:
                raise VoicePipelineError("Kokoro TTS model is not loaded.")
            audio = self._tts.generate(clean, sid=spec.speaker_id, speed=clamped_speed)
            samples = np.asarray(audio.samples, dtype=np.float32).reshape(-1)
            sample_rate = int(getattr(audio, "sample_rate", 24000))
            return (samples, sample_rate)

    def speak(
        self,
        text: str,
        *,
        tts_dir: Path,
        voice_id: str = "am_michael",
        speed: float = 1.0,
        volume: float = 0.9,
        on_finished: Callable[[], None] | None = None,
        blocking: bool = False,
    ) -> bool:
        """Synthesize and play English speech without blocking the UI thread."""
        clean = sanitize_speech_text(text)
        if not clean:
            if on_finished is not None:
                on_finished()
            return False

        self.stop()
        if not self.is_loaded:
            self.load(tts_dir)

        clamped_vol = max(0.0, min(1.0, float(volume)))
        self._stop_event.clear()
        self._speaking = True

        def _play_worker() -> None:
            try:
                samples, sample_rate = self.synthesize(clean, voice_id=voice_id, speed=speed)
                if self._stop_event.is_set() or samples.size == 0:
                    return
                scaled = np.clip(samples * clamped_vol, -1.0, 1.0).astype(np.float32, copy=False)
                self._play_pcm_chunks(scaled, sample_rate)
            finally:
                self._speaking = False
                if on_finished is not None:
                    on_finished()

        if blocking:
            _play_worker()
        else:
            t = threading.Thread(target=_play_worker, daemon=True)
            self._speak_thread = t
            t.start()
        return True

    def _play_pcm_chunks(self, samples: np.ndarray, sample_rate: int) -> None:
        import sounddevice as sd

        block_frames = max(512, int(sample_rate * 0.05))
        with sd.OutputStream(samplerate=sample_rate, channels=1, dtype="float32") as stream:
            pos = 0
            total = samples.size
            while pos < total and not self._stop_event.is_set():
                end = min(pos + block_frames, total)
                chunk = samples[pos:end].reshape(-1, 1)
                stream.write(chunk)
                pos = end

    def stop(self) -> None:
        self._stop_event.set()
        thread = self._speak_thread
        if thread is not None and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=1.0)
        with contextlib.suppress(Exception):
            import sounddevice as sd

            sd.stop()
        self._speaking = False

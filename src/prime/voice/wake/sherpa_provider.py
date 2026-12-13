"""Offline sherpa-onnx wake-word ("Hey PRIME") and Silero VAD v4 detectors."""

from __future__ import annotations

import gc
import os
import tempfile
import threading
import time
from typing import Any

import numpy as np

from prime.voice.contracts import VoicePipelineError, WakeDetectionResult
from prime.voice.wake.registry import WakeModelRegistry


class SileroVADDetector:
    """Offline Silero VAD v4 wrapper running strictly in RAM on CPU."""

    def __init__(
        self,
        *,
        threshold: float = 0.50,
        min_silence_s: float = 1.2,
        min_speech_s: float = 0.16,
        max_speech_s: float = 20.0,
    ) -> None:
        self._threshold = max(0.1, min(0.95, float(threshold)))
        self._min_silence_s = max(0.2, min(5.0, float(min_silence_s)))
        self._min_speech_s = max(0.08, min(1.0, float(min_speech_s)))
        self._max_speech_s = max(3.0, min(60.0, float(max_speech_s)))
        self._lock = threading.Lock()
        self._vad: Any = None
        self._remainder = np.empty(0, dtype=np.float32)

    @property
    def is_loaded(self) -> bool:
        return self._vad is not None

    def load(self, registry: WakeModelRegistry, *, slug: str = "silero-vad-v4") -> None:
        vad_path = registry.resolve_file(slug, "silero_vad_v4.onnx")
        if not vad_path.is_file():
            raise FileNotFoundError(
                f"Local Silero VAD v4 model missing at {vad_path!s}. Explicit download required."
            )
        with self._lock:
            self.unload()
            import sherpa_onnx

            cfg = sherpa_onnx.VadModelConfig(
                silero_vad=sherpa_onnx.SileroVadModelConfig(
                    model=str(vad_path),
                    threshold=self._threshold,
                    min_silence_duration=self._min_silence_s,
                    min_speech_duration=self._min_speech_s,
                    max_speech_duration=self._max_speech_s,
                    window_size=512,
                ),
                sample_rate=16000,
                num_threads=1,
                provider="cpu",
                debug=False,
            )
            self._vad = sherpa_onnx.VoiceActivityDetector(cfg, buffer_size_in_seconds=12.0)
            self._remainder = np.empty(0, dtype=np.float32)

    def reset(self) -> None:
        with self._lock:
            if self._vad is not None:
                self._vad.reset()
            self._remainder = np.empty(0, dtype=np.float32)

    def unload(self) -> None:
        with self._lock:
            self._vad = None
            self._remainder = np.empty(0, dtype=np.float32)
            gc.collect()

    def process_samples(self, samples: np.ndarray) -> tuple[bool, bool]:
        """Feed 16 kHz mono float32 PCM; return (speech_active, segment_completed)."""
        arr = np.asarray(samples, dtype=np.float32).reshape(-1)
        if arr.size == 0:
            return (False, False)

        with self._lock:
            if self._vad is None:
                return (False, False)

            combined = np.concatenate([self._remainder, arr]) if self._remainder.size > 0 else arr

            pos = 0
            completed = False
            while pos + 512 <= combined.size:
                window = combined[pos : pos + 512]
                self._vad.accept_waveform(window)
                pos += 512
                # Always pop completed internal C++ segments so memory remains flat 24/7
                while not self._vad.empty():
                    completed = True
                    self._vad.pop()

            self._remainder = (
                combined[pos:].copy() if pos < combined.size else np.empty(0, dtype=np.float32)
            )
            speech_now = bool(self._vad.is_speech_detected())
            return (speech_now, completed)


class SherpaWakeWordEngine:
    """Offline sherpa-onnx Zipformer KeywordSpotter tuned for 'Hey PRIME'."""

    def __init__(
        self,
        *,
        wake_phrase: str = "Hey PRIME",
        boost_score: float = 2.0,
        trigger_threshold: float = 0.20,
        num_threads: int = 1,
    ) -> None:
        self._wake_phrase = wake_phrase
        self._boost_score = float(boost_score)
        self._trigger_threshold = float(trigger_threshold)
        self._num_threads = max(1, min(4, int(num_threads)))
        self._lock = threading.Lock()
        self._kws: Any = None
        self._stream: Any = None

    @property
    def is_loaded(self) -> bool:
        return self._kws is not None and self._stream is not None

    @property
    def wake_phrase(self) -> str:
        return self._wake_phrase

    def configure(
        self,
        *,
        wake_phrase: str | None = None,
        boost_score: float | None = None,
        trigger_threshold: float | None = None,
    ) -> None:
        if wake_phrase is not None and wake_phrase.strip():
            self._wake_phrase = wake_phrase.strip()
        if boost_score is not None:
            self._boost_score = float(boost_score)
        if trigger_threshold is not None:
            self._trigger_threshold = float(trigger_threshold)

    def load(
        self, registry: WakeModelRegistry, *, slug: str = "sherpa-kws-gigaspeech-3.3m"
    ) -> None:
        if not registry.is_installed(slug):
            raise FileNotFoundError(
                f"Local wake-word package '{slug}' is missing under {registry.wake_dir!s}."
            )
        tokens_path = registry.resolve_file(slug, "tokens.txt")
        enc_path = registry.resolve_file(slug, "encoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx")
        dec_path = registry.resolve_file(slug, "decoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx")
        jnr_path = registry.resolve_file(slug, "joiner-epoch-12-avg-2-chunk-16-left-64.int8.onnx")
        kw_line = registry.build_keywords_line(
            self._wake_phrase,
            boost_score=self._boost_score,
            trigger_threshold=self._trigger_threshold,
            kws_slug=slug,
        )

        with self._lock:
            self.unload()
            import sherpa_onnx

            fd, tmp_kw_path = tempfile.mkstemp(prefix="prime_kw_", suffix=".txt")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(kw_line)
                kws = sherpa_onnx.KeywordSpotter(
                    tokens=str(tokens_path),
                    encoder=str(enc_path),
                    decoder=str(dec_path),
                    joiner=str(jnr_path),
                    num_threads=self._num_threads,
                    keywords_file=tmp_kw_path,
                    keywords_score=self._boost_score,
                    keywords_threshold=self._trigger_threshold,
                    provider="cpu",
                )
            finally:
                if os.path.exists(tmp_kw_path):
                    os.unlink(tmp_kw_path)

            self._kws = kws
            self._stream = kws.create_stream()

    def reset(self) -> None:
        with self._lock:
            if (
                self._kws is not None
                and self._stream is not None
                and hasattr(self._kws, "reset_stream")
            ):
                self._kws.reset_stream(self._stream)

    def unload(self) -> None:
        with self._lock:
            self._stream = None
            self._kws = None
            gc.collect()

    def accept_samples(
        self,
        samples: np.ndarray,
        *,
        sample_rate: int = 16000,
    ) -> WakeDetectionResult:
        """Process streaming 16 kHz mono float32 PCM samples strictly locally."""
        if not self.is_loaded:
            raise VoicePipelineError("Wake-word engine is not loaded.")
        if sample_rate != 16000:
            raise VoicePipelineError(
                f"Expected 16000 Hz audio for wake-word, got {sample_rate} Hz."
            )

        arr = np.asarray(samples, dtype=np.float32).reshape(-1)
        if arr.size == 0:
            return WakeDetectionResult(detected=False)

        start = time.perf_counter()
        with self._lock:
            if self._kws is None or self._stream is None:
                return WakeDetectionResult(detected=False)
            self._stream.accept_waveform(16000, arr)
            while self._kws.is_ready(self._stream):
                self._kws.decode_stream(self._stream)
                result = str(self._kws.get_result(self._stream) or "").strip()
                if result:
                    self._kws.reset_stream(self._stream)
                    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
                    return WakeDetectionResult(detected=True, phrase=result, latency_ms=latency_ms)
        return WakeDetectionResult(detected=False)

    def flush(self) -> WakeDetectionResult:
        """Finalize queued frames (useful in finite offline WAV tests)."""
        if not self.is_loaded:
            return WakeDetectionResult(detected=False)
        start = time.perf_counter()
        with self._lock:
            if self._kws is None or self._stream is None:
                return WakeDetectionResult(detected=False)
            self._stream.input_finished()
            while self._kws.is_ready(self._stream):
                self._kws.decode_stream(self._stream)
                result = str(self._kws.get_result(self._stream) or "").strip()
                if result:
                    self._kws.reset_stream(self._stream)
                    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
                    return WakeDetectionResult(detected=True, phrase=result, latency_ms=latency_ms)
            self._kws.reset_stream(self._stream)
        return WakeDetectionResult(detected=False)

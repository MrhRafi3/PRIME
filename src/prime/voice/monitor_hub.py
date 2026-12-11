"""Shared 16 kHz RAM-only audio hub for Standby wake-word, Double-Clap, and hands-free capture."""

from __future__ import annotations

import contextlib
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

import numpy as np

from prime.voice.audio_capture import compute_rms
from prime.voice.contracts import VoicePipelineError, WakeDetectionResult
from prime.voice.double_clap import DoubleClapConfig, DoubleClapDetector
from prime.voice.wake.sherpa_provider import SherpaWakeWordEngine, SileroVADDetector


class HubMode(StrEnum):
    OFF = "off"
    STANDBY = "standby"
    LISTENING_PTT = "listening_ptt"
    LISTENING_HANDSFREE = "listening_handsfree"
    SUSPENDED_MUTED = "suspended_muted"
    MIC_UNAVAILABLE = "mic_unavailable"


@dataclass(frozen=True, slots=True)
class MonitorHubConfig:
    sample_rate: int = 16000
    block_size: int = 512
    preroll_seconds: float = 1.4
    max_utterance_seconds: float = 20.0
    silence_endpoint_seconds: float = 1.2
    vad_hangover_seconds: float = 1.2
    refractory_seconds: float = 1.5
    speech_rms_fallback: float = 0.015


class AudioMonitorHub:
    """Single-stream bounded RAM hub eliminating dual CoreAudio stream contention."""

    def __init__(
        self,
        config: MonitorHubConfig | None = None,
        *,
        clap_config: DoubleClapConfig | None = None,
        wake_engine: SherpaWakeWordEngine | None = None,
        vad_detector: SileroVADDetector | None = None,
        stream_factory: Callable[..., Any] | None = None,
        device_checker: Callable[[], bool] | None = None,
        on_wake: Callable[[WakeDetectionResult], None] | None = None,
        on_double_clap: Callable[[], None] | None = None,
        on_utterance_ready: Callable[[np.ndarray], None] | None = None,
        on_level: Callable[[float, float], None] | None = None,
        on_device_lost: Callable[[str], None] | None = None,
    ) -> None:
        self._cfg = config or MonitorHubConfig()
        self._clap_detector = DoubleClapDetector(clap_config)
        self._wake = wake_engine
        self._vad = vad_detector
        self._stream_factory = stream_factory
        self._device_checker = device_checker or self._default_has_input_device
        self._on_wake = on_wake
        self._on_double_clap = on_double_clap
        self._on_utterance_ready = on_utterance_ready
        self._on_level = on_level
        self._on_device_lost = on_device_lost

        self._lock = threading.RLock()
        self._stream: Any = None
        self._mode = HubMode.OFF
        self._wake_enabled = False
        self._double_clap_enabled = False
        self._privacy_muted = False

        max_preroll_chunks = max(
            1, int((self._cfg.sample_rate * self._cfg.preroll_seconds) / self._cfg.block_size)
        )
        self._preroll: deque[np.ndarray] = deque(maxlen=max_preroll_chunks)
        self._capture_chunks: list[np.ndarray] = []
        self._capture_samples = 0
        self._max_capture_samples = int(self._cfg.sample_rate * self._cfg.max_utterance_seconds)
        self._capture_started_ts = 0.0
        self._last_speech_ts = 0.0
        self._saw_speech_in_turn = False
        self._vad_active_until = 0.0
        self._refractory_until = 0.0
        self._last_error = ""

    @staticmethod
    def _default_has_input_device() -> bool:
        try:
            import sounddevice as sd

            return any(int(dev.get("max_input_channels", 0)) > 0 for dev in sd.query_devices())
        except Exception:
            return False

    @property
    def mode(self) -> HubMode:
        with self._lock:
            return self._mode

    @property
    def is_stream_active(self) -> bool:
        with self._lock:
            return self._stream is not None and self._mode in {
                HubMode.STANDBY,
                HubMode.LISTENING_PTT,
                HubMode.LISTENING_HANDSFREE,
            }

    @property
    def last_error(self) -> str:
        with self._lock:
            return self._last_error

    def set_triggers(
        self,
        *,
        wake_enabled: bool | None = None,
        double_clap_enabled: bool | None = None,
        privacy_muted: bool | None = None,
    ) -> None:
        with self._lock:
            if wake_enabled is not None:
                self._wake_enabled = bool(wake_enabled)
            if double_clap_enabled is not None:
                self._double_clap_enabled = bool(double_clap_enabled)
            if privacy_muted is not None:
                self._privacy_muted = bool(privacy_muted)
            if self._privacy_muted:
                self._stop_stream_locked(HubMode.SUSPENDED_MUTED)

    def start_standby(self) -> HubMode:
        """Open single standby stream if opted in, unmuted, and input device present."""
        with self._lock:
            if self._privacy_muted:
                self._stop_stream_locked(HubMode.SUSPENDED_MUTED)
                return self._mode
            if not (self._wake_enabled or self._double_clap_enabled):
                self._stop_stream_locked(HubMode.OFF)
                return self._mode
            if not self._device_checker():
                self._last_error = "No active microphone input device detected."
                self._stop_stream_locked(HubMode.MIC_UNAVAILABLE)
                return self._mode

            self._ensure_stream_locked()
            self._wipe_capture_locked()
            self._clap_detector.reset()
            if self._wake is not None:
                self._wake.reset()
            if self._vad is not None:
                self._vad.reset()
            self._mode = HubMode.STANDBY
            self._last_error = ""
            return self._mode

    def stop_standby(self) -> None:
        with self._lock:
            new_mode = HubMode.SUSPENDED_MUTED if self._privacy_muted else HubMode.OFF
            self._stop_stream_locked(new_mode)

    def begin_ptt_capture(self) -> None:
        with self._lock:
            if not self._device_checker():
                self._last_error = "Microphone input device unavailable."
                self._stop_stream_locked(HubMode.MIC_UNAVAILABLE)
                raise VoicePipelineError(self._last_error)
            self._ensure_stream_locked()
            self._wipe_capture_locked()
            self._capture_started_ts = time.monotonic()
            self._mode = HubMode.LISTENING_PTT

    def begin_handsfree_capture(self, *, seed_preroll_s: float = 0.0) -> None:
        with self._lock:
            if not self._device_checker():
                self._stop_stream_locked(HubMode.MIC_UNAVAILABLE)
                return
            self._ensure_stream_locked()
            self._wipe_capture_locked()
            now = time.monotonic()
            self._capture_started_ts = now
            self._last_speech_ts = now
            self._saw_speech_in_turn = False
            if self._vad is not None:
                self._vad.reset()

            if seed_preroll_s > 0.0 and self._preroll:
                max_chunks = max(
                    1, int((self._cfg.sample_rate * seed_preroll_s) / self._cfg.block_size)
                )
                tail = list(self._preroll)[-max_chunks:]
                for c in tail:
                    copy_c = c.copy()
                    self._capture_chunks.append(copy_c)
                    self._capture_samples += copy_c.size
            self._wipe_preroll_locked()
            self._mode = HubMode.LISTENING_HANDSFREE

    def finish_capture_and_consume(self, *, return_to_standby: bool = True) -> np.ndarray:
        """Consume bounded PCM capture and scrub all internal RAM buffers immediately."""
        with self._lock:
            if not self._capture_chunks:
                audio = np.empty(0, dtype=np.float32)
            else:
                audio = np.concatenate(self._capture_chunks).astype(np.float32, copy=False)
            self._wipe_capture_locked()
            self._refractory_until = time.monotonic() + self._cfg.refractory_seconds

            if (
                return_to_standby
                and not self._privacy_muted
                and (self._wake_enabled or self._double_clap_enabled)
            ):
                if self._stream is not None:
                    self._mode = HubMode.STANDBY
                    self._clap_detector.reset()
                    if self._wake is not None:
                        self._wake.reset()
                    if self._vad is not None:
                        self._vad.reset()
                else:
                    self._mode = HubMode.OFF
            else:
                target = HubMode.SUSPENDED_MUTED if self._privacy_muted else HubMode.OFF
                self._stop_stream_locked(target)
            return audio

    def cancel_capture(self, *, return_to_standby: bool = True) -> None:
        with self._lock:
            self._wipe_capture_locked()
            self._refractory_until = time.monotonic() + 0.8
            if (
                return_to_standby
                and not self._privacy_muted
                and (self._wake_enabled or self._double_clap_enabled)
            ):
                self._mode = HubMode.STANDBY if self._stream is not None else HubMode.OFF
                self._clap_detector.reset()
                if self._wake is not None:
                    self._wake.reset()
            else:
                target = HubMode.SUSPENDED_MUTED if self._privacy_muted else HubMode.OFF
                self._stop_stream_locked(target)

    def push_test_chunk(self, samples: np.ndarray, *, timestamp: float | None = None) -> None:
        """Deterministic test injection bypassing hardware microphone streams."""
        self._process_frame(
            np.asarray(samples, dtype=np.float32).reshape(-1),
            now=time.monotonic() if timestamp is None else timestamp,
        )

    def _ensure_stream_locked(self) -> None:
        if self._stream is not None:
            return
        if self._stream_factory is not None:
            stream = self._stream_factory(
                samplerate=self._cfg.sample_rate,
                channels=1,
                blocksize=self._cfg.block_size,
                dtype="float32",
                callback=self._audio_callback,
            )
        else:
            import sounddevice as sd

            stream = sd.InputStream(
                samplerate=self._cfg.sample_rate,
                channels=1,
                blocksize=self._cfg.block_size,
                dtype="float32",
                callback=self._audio_callback,
            )
        try:
            stream.start()
        except Exception as exc:
            self._last_error = f"Audio input stream failed: {exc}"
            raise VoicePipelineError(self._last_error) from exc
        self._stream = stream

    def _stop_stream_locked(self, new_mode: HubMode) -> None:
        self._mode = new_mode
        self._wipe_capture_locked()
        self._wipe_preroll_locked()
        self._clap_detector.reset()
        if self._wake is not None:
            self._wake.reset()
        if self._vad is not None:
            self._vad.reset()
        if self._stream is not None:
            try:
                with contextlib.suppress(Exception):
                    self._stream.stop()
            finally:
                with contextlib.suppress(Exception):
                    self._stream.close()
                self._stream = None

    def _wipe_capture_locked(self) -> None:
        for c in self._capture_chunks:
            c.fill(0.0)
        self._capture_chunks.clear()
        self._capture_samples = 0

    def _wipe_preroll_locked(self) -> None:
        for c in self._preroll:
            c.fill(0.0)
        self._preroll.clear()

    def _audio_callback(
        self,
        indata: np.ndarray,
        _frames: int,
        _time_info: Any,
        status: Any,
    ) -> None:
        if status and getattr(status, "input_overflow", False) is False:
            # Handle macOS stream disconnect / device removal
            status_text = str(status).strip()
            if "error" in status_text.lower() or "stopped" in status_text.lower():
                self._handle_device_failure(status_text)
                return
        try:
            mono = np.asarray(indata, dtype=np.float32).reshape(-1).copy()
            self._process_frame(mono, now=time.monotonic())
        except Exception as exc:
            self._handle_device_failure(str(exc))

    def _handle_device_failure(self, reason: str) -> None:
        with self._lock:
            self._last_error = reason
            self._stop_stream_locked(HubMode.MIC_UNAVAILABLE)
        if self._on_device_lost is not None:
            self._on_device_lost(reason)

    def _process_frame(self, mono: np.ndarray, *, now: float) -> None:
        if mono.size == 0:
            return
        rms = compute_rms(mono)
        wake_hit: WakeDetectionResult | None = None
        clap_hit = False
        utterance_audio: np.ndarray | None = None
        emit_level = False
        elapsed = 0.0

        with self._lock:
            if self._mode in {HubMode.OFF, HubMode.SUSPENDED_MUTED, HubMode.MIC_UNAVAILABLE}:
                return

            if self._mode == HubMode.STANDBY:
                self._preroll.append(mono)
                if now < self._refractory_until:
                    return

                if self._double_clap_enabled and self._clap_detector.process_chunk(
                    mono, timestamp=now
                ):
                    clap_hit = True
                    self._refractory_until = now + self._cfg.refractory_seconds

                if (
                    not clap_hit
                    and self._wake_enabled
                    and self._wake is not None
                    and self._wake.is_loaded
                ):
                    speech_active = True
                    if self._vad is not None and self._vad.is_loaded:
                        vad_speech, _ = self._vad.process_samples(mono)
                        if vad_speech or rms >= self._cfg.speech_rms_fallback:
                            self._vad_active_until = now + self._cfg.vad_hangover_seconds
                        speech_active = now <= self._vad_active_until
                    if speech_active:
                        res = self._wake.accept_samples(mono, sample_rate=self._cfg.sample_rate)
                        if res.detected:
                            wake_hit = res
                            self._refractory_until = now + self._cfg.refractory_seconds

            elif self._mode in {HubMode.LISTENING_PTT, HubMode.LISTENING_HANDSFREE}:
                remaining = self._max_capture_samples - self._capture_samples
                if remaining > 0:
                    clipped = mono[:remaining].copy()
                    self._capture_chunks.append(clipped)
                    self._capture_samples += clipped.size
                elapsed = max(0.0, now - self._capture_started_ts)
                emit_level = True

                if self._mode == HubMode.LISTENING_HANDSFREE:
                    is_speech = rms >= self._cfg.speech_rms_fallback
                    if self._vad is not None and self._vad.is_loaded:
                        vad_speech, _ = self._vad.process_samples(mono)
                        is_speech = vad_speech or (rms >= self._cfg.speech_rms_fallback)
                    if is_speech:
                        self._saw_speech_in_turn = True
                        self._last_speech_ts = now

                    silence_gap = now - self._last_speech_ts
                    timeout_hit = (
                        self._capture_samples >= self._max_capture_samples
                        or elapsed >= self._cfg.max_utterance_seconds
                    )
                    no_speech_timeout = (not self._saw_speech_in_turn) and elapsed >= max(
                        3.5, self._cfg.silence_endpoint_seconds * 2.5
                    )
                    endpoint_hit = self._saw_speech_in_turn and (
                        silence_gap >= self._cfg.silence_endpoint_seconds
                    )
                    if endpoint_hit or timeout_hit or no_speech_timeout:
                        utterance_audio = self.finish_capture_and_consume(return_to_standby=True)

        if emit_level and self._on_level is not None:
            self._on_level(min(1.0, rms * 6.0), elapsed)
        if clap_hit and self._on_double_clap is not None:
            self._on_double_clap()
        if wake_hit is not None and self._on_wake is not None:
            self._on_wake(wake_hit)
        if utterance_audio is not None and self._on_utterance_ready is not None:
            self._on_utterance_ready(utterance_audio)

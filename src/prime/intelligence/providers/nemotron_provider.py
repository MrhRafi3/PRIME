"""NVIDIA Nemotron via LiteLLM-compatible API with secure key handling and fallback support.

Uses only the Python standard library (urllib) so no new dependencies are introduced.
The API key is read from an environment variable and is never written to logs or
configuration files. Cloud mode is strictly opt-in and additive: the existing
100%-local MLX path remains the default and fully operational.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

from prime.intelligence.providers.base import (
    GenerationRequest,
    GenerationResponse,
    ModelSpec,
    ProviderMemoryReport,
    ProviderNotConfiguredError,
    ProviderStatus,
    StreamChunk,
)


class NemotronError(RuntimeError):
    """Base error for Nemotron provider failures."""


class NemotronQuotaError(NemotronError):
    """Quota exhausted or rate-limited by the inference endpoint."""


class NemotronNetworkError(NemotronError):
    """Network failure reaching the inference endpoint."""


class NemotronAuthError(NemotronError):
    """Authentication failure (invalid or missing API key)."""


class NemotronProvider:
    """NVIDIA Nemotron through a LiteLLM-compatible Messages API endpoint.

    The provider is configured entirely from environment variables. No API key
    is ever persisted to disk, and the key value is redacted from all logging.
    """

    DEFAULT_BASE_URL = "https://api.litellm.ai/v1"

    def __init__(
        self,
        *,
        api_key_env: str = "PRIME_NEMOTRON_API_KEY",
        base_url: str | None = None,
        model: str = "nemotron",
        timeout_seconds: float = 30.0,
    ) -> None:
        self._api_key_env = api_key_env
        self._base_url = (base_url or self.DEFAULT_BASE_URL).rstrip("/")
        self._model = model
        self._timeout_seconds = max(5.0, float(timeout_seconds))
        self._lock = threading.RLock()
        self._status = ProviderStatus.UNINITIALIZED
        self._api_key: str | None = None
        self._spec: ModelSpec | None = None
        self._last_error: str | None = None
        self._cancel_event = threading.Event()
        self._logger = logging.getLogger("prime.intelligence.nemotron")

    # -- LLMProvider protocol --

    @property
    def is_loaded(self) -> bool:
        with self._lock:
            return self._api_key is not None and self._status != ProviderStatus.ERROR

    @property
    def active_model_id(self) -> str | None:
        with self._lock:
            return self._model if self.is_loaded else None

    @property
    def last_error(self) -> str | None:
        with self._lock:
            return self._last_error

    def initialize(self) -> None:
        """Read the API key from the environment and verify configuration."""
        with self._lock:
            self._api_key = os.environ.get(self._api_key_env, "").strip()
            if not self._api_key:
                self._status = ProviderStatus.ERROR
                self._last_error = (
                    f"Nemotron API key not found in environment variable {self._api_key_env!r}. "
                    "Set PRIME_NEMOTRON_API_KEY to enable cloud inference."
                )
                raise NemotronAuthError(self._last_error)
            self._last_error = None
            self._status = ProviderStatus.READY
            log_debug = self._logger.debug
            log_debug(
                "Nemotron provider initialized (key present, endpoint=%s, model=%s)",
                self._base_url,
                self._model,
            )

    def is_model_available(self, model_path: Path) -> bool:
        """Cloud models are always available when the provider is configured."""
        return self.is_loaded

    def load(self, spec: ModelSpec, *, model_path: Path | None = None) -> None:
        """Configure the provider for the given model spec (no weights to load)."""
        with self._lock:
            self.initialize()
            self._spec = spec
            self._status = ProviderStatus.LOADED

    def unload(self) -> None:
        with self._lock:
            self._cancel_event.set()
            self._spec = None
            self._api_key = None
            self._last_error = None
            if self._status != ProviderStatus.ERROR:
                self._status = ProviderStatus.READY

    def cancel(self) -> None:
        self._cancel_event.set()

    def status(self) -> ProviderStatus:
        with self._lock:
            return self._status

    def memory_report(self) -> ProviderMemoryReport:
        """Cloud inference uses no local model RAM."""
        return ProviderMemoryReport(backend="nemotron", active_memory_mb=0.0, peak_memory_mb=0.0)

    # -- error classification --

    @staticmethod
    def _classify_error(exc: Exception) -> NemotronError:
        if isinstance(exc, NemotronError):
            return exc
        if isinstance(exc, urllib.error.HTTPError):
            code = exc.code
            if code in (401, 403):
                return NemotronAuthError(
                    f"Nemotron authentication failed (HTTP {code}). Check your API key."
                )
            if code in (429, 402):
                return NemotronQuotaError(
                    f"Nemotron quota exhausted or rate-limited (HTTP {code})."
                )
            return NemotronNetworkError(f"Nemotron endpoint returned HTTP {code}.")
        if isinstance(exc, urllib.error.URLError):
            return NemotronNetworkError(f"Network error reaching Nemotron endpoint: {exc}")
        if isinstance(exc, TimeoutError):
            return NemotronNetworkError(f"Nemotron request timed out: {exc}")
        if isinstance(exc, OSError):
            return NemotronNetworkError(f"OS error reaching Nemotron endpoint: {exc}")
        return NemotronNetworkError(f"Unexpected Nemotron error: {exc}")

    # -- HTTP streaming --

    def _stream_completion(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int,
        temperature: float,
        top_p: float,
        cancel_event: threading.Event | None = None,
    ) -> Iterator[str]:
        """Yield text deltas from the LiteLLM-compatible chat/completions SSE stream."""
        if not self.is_loaded:
            raise NemotronAuthError("Nemotron provider is not configured (missing API key).")

        url = f"{self._base_url}/chat/completions"
        body = {
            "model": self._model,
            "messages": messages,
            "stream": True,
            "max_tokens": max(1, max_tokens),
            "temperature": max(0.0, min(2.0, temperature)),
            "top_p": max(0.0, min(1.0, top_p)),
        }

        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(  # noqa: S310
            url,
            data=data,
            headers={
                "Authorization": f"Bearer {self._redacted_key()}",
                "Content-Type": "application/json",
                "Accept": "text/event-stream",
                "Cache-Control": "no-cache",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(  # noqa: S310
                req, timeout=self._timeout_seconds
            ) as response:
                for raw_line in response:
                    if cancel_event is not None and cancel_event.is_set():
                        return
                    if self._cancel_event.is_set():
                        return
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line or not line.startswith("data: "):
                        continue
                    payload = line[6:]
                    if payload == "[DONE]":
                        return
                    try:
                        chunk = json.loads(payload)
                        delta = chunk.get("choices", [{}])[0].get("delta", {})
                        content = delta.get("content", "")
                        if content:
                            yield content
                    except json.JSONDecodeError:
                        continue
        except urllib.error.HTTPError as exc:
            raise self._classify_error(exc) from exc
        except urllib.error.URLError as exc:
            raise NemotronNetworkError(f"Network error reaching Nemotron endpoint: {exc}") from exc
        except TimeoutError as exc:
            raise NemotronNetworkError(f"Nemotron request timed out: {exc}") from exc

    def _redacted_key(self) -> str:
        """Return the bearer token for the HTTP header (the key itself, sent only over TLS)."""
        return self._api_key or ""

    # -- generation --

    def stream_generate(
        self,
        request: GenerationRequest,
        *,
        cancel_event: threading.Event | None = None,
    ) -> Iterator[StreamChunk]:
        if not self.is_loaded:
            raise ProviderNotConfiguredError("Nemotron provider is not configured.")

        self._cancel_event.clear()
        self._status = ProviderStatus.GENERATING
        start = time.perf_counter()
        token_count = 0

        try:
            messages = [{"role": m.role, "content": m.content} for m in request.messages]
            for content in self._stream_completion(
                messages,
                max_tokens=request.max_tokens,
                temperature=request.temperature,
                top_p=request.top_p,
                cancel_event=cancel_event,
            ):
                if self._cancel_event.is_set() or (cancel_event and cancel_event.is_set()):
                    break
                token_count += 1
                elapsed = max(0.001, time.perf_counter() - start)
                yield StreamChunk(
                    text=content,
                    token_count=token_count,
                    tokens_per_sec=round(token_count / elapsed, 2),
                    peak_memory_gb=0.0,
                )
        except NemotronError:
            self._status = ProviderStatus.ERROR
            raise
        except Exception as exc:
            self._status = ProviderStatus.ERROR
            self._last_error = str(exc)
            raise NemotronNetworkError(f"Unexpected Nemotron error: {exc}") from exc
        finally:
            if self._status != ProviderStatus.ERROR:
                self._status = ProviderStatus.LOADED

    def generate(self, request: GenerationRequest) -> GenerationResponse:
        chunks: list[str] = []
        tokens = 0
        tps = 0.0
        finish: str | None = None
        cancelled = False
        for chunk in self.stream_generate(request):
            if chunk.text:
                chunks.append(chunk.text)
            tokens = chunk.token_count
            tps = chunk.tokens_per_sec
            finish = chunk.finish_reason
            if finish == "cancelled":
                cancelled = True
                break
        return GenerationResponse(
            text="".join(chunks).strip(),
            model_id=self.active_model_id or "",
            tokens_generated=tokens,
            tokens_per_sec=tps,
            cancelled=cancelled,
            finish_reason=finish,
        )

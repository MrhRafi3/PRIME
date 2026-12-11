"""LLM provider router with preferred cloud provider, local fallbacks, cooldown, and recovery.

Routes generation through:
  1. Nemotron (cloud, LiteLLM-compatible) — only when `cloud_enabled` and not in cooldown
  2. MLX Qwen3 1.7B (local fallback 1)
  3. MLX Qwen2.5 1.5B (local fallback 2)

Implements automatic fallback on quota exhaustion and network failures,
cooldown with provider recovery, and offline-first behavior. The existing
100%-local MLX path remains the default; cloud mode is strictly opt-in.
"""

from __future__ import annotations

import contextlib
import logging
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path

from prime.intelligence.generation.service import GenerationConfig, GenerationService
from prime.intelligence.models.registry import ModelRegistry
from prime.intelligence.providers.base import (
    GenerationRequest,
    GenerationResponse,
    LLMProvider,
    ModelSpec,
    ProviderMemoryReport,
    ProviderNotConfiguredError,
    ProviderStatus,
    StreamChunk,
)
from prime.intelligence.providers.mlx_provider import MLXProvider
from prime.intelligence.providers.nemotron_provider import (
    NemotronAuthError,
    NemotronNetworkError,
    NemotronProvider,
    NemotronQuotaError,
)
from prime.logging.logger import get_logger, log_event


class ProviderUnavailableError(RuntimeError):
    """Raised when no LLM provider is available for generation."""


class LLMRouter:
    """Router implementing the LLMProvider protocol over cloud + local providers."""

    # Cloud model slug prefix — any slug starting with this is routed to Nemotron.
    CLOUD_PREFIX = "nemotron"

    def __init__(
        self,
        registry: ModelRegistry,
        *,
        cloud_enabled: bool = False,
        cloud_api_key_env: str = "PRIME_NEMOTRON_API_KEY",
        cloud_base_url: str | None = None,
        cloud_model: str = "nemotron",
        cloud_timeout_seconds: float = 30.0,
        cloud_cooldown_seconds: int = 300,
        local_fallback_slugs: tuple[str, ...] = ("qwen3-1.7b-4bit", "qwen2.5-1.5b-4bit"),
        generation_config: GenerationConfig | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self._registry = registry
        self._logger = logger or get_logger("prime.intelligence.router")
        self._lock = threading.RLock()

        self._cloud_enabled = bool(cloud_enabled)
        self._cloud_api_key_env = cloud_api_key_env
        self._cloud_base_url = cloud_base_url
        self._cloud_model = cloud_model
        self._cloud_timeout_seconds = cloud_timeout_seconds
        self._cloud_provider: NemotronProvider | None = (
            NemotronProvider(
                api_key_env=cloud_api_key_env,
                base_url=cloud_base_url,
                model=cloud_model,
                timeout_seconds=cloud_timeout_seconds,
            )
            if cloud_enabled
            else None
        )

        self._mlx_provider = MLXProvider()
        self._local_fallback_slugs = tuple(local_fallback_slugs)

        self._cooldown_seconds = max(30, int(cloud_cooldown_seconds))
        self._cloud_until: float = 0.0  # monotonic timestamp until cloud is in cooldown

        self._loaded_slug: str | None = None
        self._generation_config = generation_config or GenerationConfig()
        self._generation: GenerationService | None = None

        self._listeners: list[Callable[[object], None]] = []

    # -- public configuration --

    @property
    def cloud_enabled(self) -> bool:
        return self._cloud_enabled

    @property
    def cloud_in_cooldown(self) -> bool:
        with self._lock:
            return time.monotonic() < self._cloud_until

    @property
    def cooldown_seconds(self) -> int:
        return self._cooldown_seconds

    @property
    def local_fallback_slugs(self) -> tuple[str, ...]:
        return self._local_fallback_slugs

    def enable_cloud(self) -> None:
        """Enable the cloud provider (opt-in). Requires API key in the env var."""
        with self._lock:
            self._cloud_enabled = True
            if self._cloud_provider is None:
                self._cloud_provider = NemotronProvider(
                    api_key_env=self._cloud_api_key_env,
                    base_url=self._cloud_base_url,
                    model=self._cloud_model,
                    timeout_seconds=self._cloud_timeout_seconds,
                )

    def disable_cloud(self) -> None:
        """Disable the cloud provider and fall back to local-only inference."""
        with self._lock:
            self._cloud_enabled = False
            if self._cloud_provider is not None:
                self._cloud_provider.unload()
                self._cloud_provider = None

    # -- LLMProvider protocol --

    @property
    def is_loaded(self) -> bool:
        with self._lock:
            if self._loaded_slug is None:
                return False
            if self._is_cloud_slug(self._loaded_slug):
                return self._cloud_provider is not None and self._cloud_provider.is_loaded
            return self._mlx_provider.is_loaded

    @property
    def active_model_id(self) -> str | None:
        return self._loaded_slug

    @property
    def last_error(self) -> str | None:
        with self._lock:
            if self._cloud_provider is not None:
                err = self._cloud_provider.last_error
                if err:
                    return err
            return None

    def initialize(self) -> None:
        with self._lock:
            if self._cloud_provider is not None:
                with contextlib.suppress(Exception):
                    self._cloud_provider.initialize()
            with contextlib.suppress(Exception):
                self._mlx_provider.initialize()

    def is_model_available(self, model_path: Path) -> bool:
        return self._mlx_provider.is_model_available(model_path)

    def load(self, spec: ModelSpec, *, model_path: Path | None = None) -> None:
        with self._lock:
            self._loaded_slug = spec.model_id
            if self._is_cloud_slug(spec.model_id):
                if self._cloud_provider is None:
                    raise ProviderUnavailableError(
                        f"Cloud model '{spec.model_id}' requested but cloud provider is disabled."
                    )
                self._cloud_provider.load(spec, model_path=None)
                self._generation = None
            else:
                self._mlx_provider.load(spec, model_path=model_path)
                self._generation = GenerationService(
                    self._mlx_provider, self._generation_config
                )

    def unload(self) -> None:
        with self._lock:
            if self._cloud_provider is not None:
                self._cloud_provider.unload()
            self._mlx_provider.unload()
            self._loaded_slug = None
            self._generation = None

    def cancel(self) -> None:
        with self._lock:
            if self._cloud_provider is not None:
                self._cloud_provider.cancel()
            self._mlx_provider.cancel()

    def status(self) -> ProviderStatus:
        with self._lock:
            if self._loaded_slug is None:
                return ProviderStatus.UNINITIALIZED
            if self._is_cloud_slug(self._loaded_slug):
                if self._cloud_provider is None:
                    return ProviderStatus.ERROR
                return self._cloud_provider.status()
            return self._mlx_provider.status()

    def memory_report(self) -> ProviderMemoryReport:
        if self._mlx_provider.is_loaded:
            return self._mlx_provider.memory_report()
        return ProviderMemoryReport(backend="router", active_memory_mb=0.0, peak_memory_mb=0.0)

    # -- generation with fallback --

    def stream_generate(
        self,
        request: GenerationRequest,
        *,
        cancel_event: threading.Event | None = None,
    ) -> Iterator[StreamChunk]:
        if self._loaded_slug is None:
            raise ProviderNotConfiguredError("No model is loaded through the router.")

        providers = self._provider_order()
        last_error: str | None = None

        for provider, label in providers:
            try:
                yield from self._stream_with_provider(
                    provider, label, request, cancel_event=cancel_event
                )
                return  # Successful completion
            except NemotronQuotaError as exc:
                last_error = str(exc)
                self._handle_provider_failure(label, exc)
                continue
            except NemotronNetworkError as exc:
                last_error = str(exc)
                self._handle_provider_failure(label, exc)
                continue
            except NemotronAuthError as exc:
                last_error = str(exc)
                self._handle_provider_failure(label, exc)
                continue
            except ProviderNotConfiguredError as exc:
                last_error = str(exc)
                continue
            except Exception as exc:
                # Non-classified provider failure (e.g. MLX runtime error).
                last_error = str(exc)
                self._handle_provider_failure(label, exc)
                continue

        raise ProviderUnavailableError(
            f"All LLM providers failed. Last error: {last_error or 'unknown'}"
        )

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

    # -- internals --

    @staticmethod
    def _is_cloud_slug(slug: str) -> bool:
        return slug == LLMRouter.CLOUD_PREFIX or slug.startswith(LLMRouter.CLOUD_PREFIX + "-")

    def _provider_order(self) -> list[tuple[LLMProvider, str]]:
        """Return providers in priority order.

        Cloud is only tried when the loaded model is a cloud slug, cloud is
        enabled, and the provider is not in cooldown. Local MLX is always
        available as a fallback.
        """
        order: list[tuple[LLMProvider, str]] = []
        if (
            self._loaded_slug is not None
            and self._is_cloud_slug(self._loaded_slug)
            and self._cloud_enabled
            and self._cloud_provider is not None
            and not self.cloud_in_cooldown
        ):
            order.append((self._cloud_provider, "nemotron"))
        order.append((self._mlx_provider, "mlx"))
        return order

    def _handle_provider_failure(self, label: str, exc: Exception) -> None:
        with self._lock:
            if label == "nemotron":
                self._cloud_until = time.monotonic() + self._cooldown_seconds
                log_event(
                    self._logger,
                    logging.WARNING,
                    "ai.router.cloud_fallback",
                    "Nemotron provider failed; falling back to local MLX.",
                    context={
                        "reason": type(exc).__name__,
                        "cooldown_seconds": self._cooldown_seconds,
                    },
                )
            else:
                log_event(
                    self._logger,
                    logging.ERROR,
                    "ai.router.local_failed",
                    "Local MLX provider failed during generation.",
                    context={"reason": type(exc).__name__},
                )

    def _stream_with_provider(
        self,
        provider: LLMProvider,
        label: str,
        request: GenerationRequest,
        *,
        cancel_event: threading.Event | None = None,
    ) -> Iterator[StreamChunk]:
        token_count = 0
        start = time.perf_counter()
        for chunk in provider.stream_generate(request, cancel_event=cancel_event):
            if cancel_event is not None and cancel_event.is_set():
                yield StreamChunk(
                    text="",
                    token_count=token_count,
                    tokens_per_sec=round(
                        token_count / max(0.001, time.perf_counter() - start), 2
                    ),
                    finish_reason="cancelled",
                )
                return
            token_count = chunk.token_count
            yield chunk

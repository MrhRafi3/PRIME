"""Tests for the hybrid LLM router: Nemotron cloud provider with local MLX fallbacks."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

from prime.config.settings import load_config
from prime.intelligence.models.registry import ModelRegistry
from prime.intelligence.providers.base import (
    ChatMessage,
    GenerationRequest,
    ModelSpec,
    ProviderStatus,
    StreamChunk,
)
from prime.intelligence.providers.nemotron_provider import (
    NemotronAuthError,
    NemotronNetworkError,
    NemotronProvider,
    NemotronQuotaError,
)
from prime.intelligence.runtime.router import LLMRouter, ProviderUnavailableError


class _FakeChunk:
    def __init__(self, text: str, token_count: int, finish_reason: str | None = None) -> None:
        self.text = text
        self.generation_tokens = token_count
        self.finish_reason = finish_reason
        self.generation_tps = 10.0


class _FakeNemotronProvider:
    """Fake Nemotron provider for testing router fallback behavior."""

    def __init__(self, mode: str = "ok") -> None:
        self.mode = mode  # "ok", "quota", "network", "auth"
        self.is_loaded = True
        self.active_model_id = "nemotron"
        self.loaded = False
        self.unloaded = False
        self.cancelled = False

    def initialize(self) -> None:
        pass

    def is_model_available(self, _path: Path) -> bool:
        return True

    def load(self, _spec: ModelSpec, *, model_path: Path | None = None) -> None:
        self.loaded = True

    def unload(self) -> None:
        self.unloaded = True

    def cancel(self) -> None:
        self.cancelled = True

    def status(self) -> ProviderStatus:
        return ProviderStatus.READY

    def memory_report(self):
        from prime.intelligence.providers.base import ProviderMemoryReport

        return ProviderMemoryReport(backend="nemotron", active_memory_mb=0.0, peak_memory_mb=0.0)

    def stream_generate(self, _request, *, cancel_event=None):
        if self.mode == "quota":
            raise NemotronQuotaError("Rate limited")
        if self.mode == "network":
            raise NemotronNetworkError("Connection refused")
        if self.mode == "auth":
            raise NemotronAuthError("Invalid API key")
        # OK mode: yield chunks
        yield StreamChunk(text="Hello", token_count=1)
        yield StreamChunk(text=" world", token_count=2, finish_reason="stop")


class _FakeMLXProvider:
    """Fake MLX provider for testing."""

    def __init__(self, mode: str = "ok") -> None:
        self.mode = mode
        self.is_loaded = True
        self.active_model_id = "qwen2.5-1.5b-4bit"
        self.loaded = False
        self.unloaded = False

    def initialize(self) -> None:
        pass

    def is_model_available(self, _path: Path) -> bool:
        return True

    def load(self, _spec: ModelSpec, *, model_path: Path | None = None) -> None:
        self.loaded = True

    def unload(self) -> None:
        self.unloaded = True

    def cancel(self) -> None:
        pass

    def status(self) -> ProviderStatus:
        return ProviderStatus.READY

    def memory_report(self):
        from prime.intelligence.providers.base import ProviderMemoryReport

        return ProviderMemoryReport(backend="mlx", active_memory_mb=800.0, peak_memory_mb=900.0)

    def stream_generate(self, _request, *, cancel_event=None):
        if self.mode == "fail":
            raise RuntimeError("MLX generation failed")
        yield StreamChunk(text="Local reply", token_count=1, finish_reason="stop")


class _FakeRegistry(ModelRegistry):
    """Registry that reports models as installed."""

    def is_installed(self, slug: str) -> bool:
        return True

    def resolve_model_path(self, slug: str) -> Path:
        return Path(f"/models/{slug}")


@pytest.fixture
def registry():
    return _FakeRegistry(models_dir=Path("/tmp/test_models"))


@pytest.fixture
def router(registry):
    return LLMRouter(
        registry,
        cloud_enabled=True,
        cloud_api_key_env="PRIME_TEST_NEMOTRON_API_KEY",
        cloud_cooldown_seconds=1,
        cloud_timeout_seconds=5,
    )


@pytest.mark.unit
def test_router_cloud_disabled_uses_mlx_only(registry):
    """When cloud is disabled, only MLX provider is used."""
    r = LLMRouter(registry, cloud_enabled=False)
    assert r.cloud_enabled is False
    assert not r.cloud_in_cooldown

    # Replace MLX provider with fake
    r._mlx_provider = _FakeMLXProvider(mode="ok")
    r.load(ModelSpec(model_id="qwen2.5-1.5b-4bit", backend="mlx", quantization="4bit",
                     estimated_ram_mb=1400, max_context_tokens=4096))
    assert r.is_loaded
    response = r.generate(GenerationRequest(messages=(ChatMessage(role="user", content="hi"),)))
    assert response.text == "Local reply"


@pytest.mark.unit
def test_router_falls_back_from_quota_to_mlx(router):
    """When Nemotron returns quota error, router falls back to MLX."""
    router._cloud_provider = _FakeNemotronProvider(mode="quota")
    router._mlx_provider = _FakeMLXProvider(mode="ok")
    router.load(ModelSpec(model_id="nemotron", backend="nemotron", quantization="cloud",
                          estimated_ram_mb=0, max_context_tokens=4096))
    req = GenerationRequest(messages=(ChatMessage(role="user", content="hi"),))
    response = router.generate(req)
    assert response.text == "Local reply"
    # Cloud should be in cooldown
    assert router.cloud_in_cooldown


@pytest.mark.unit
def test_router_falls_back_from_network_to_mlx(router):
    """When Nemotron has network error, router falls back to MLX."""
    router._cloud_provider = _FakeNemotronProvider(mode="network")
    router._mlx_provider = _FakeMLXProvider(mode="ok")
    router.load(ModelSpec(model_id="nemotron", backend="nemotron", quantization="cloud",
                          estimated_ram_mb=0, max_context_tokens=4096))

    req = GenerationRequest(messages=(ChatMessage(role="user", content="hi"),))
    response = router.generate(req)
    assert response.text == "Local reply"


@pytest.mark.unit
def test_router_all_providers_fail(router):
    """When all providers fail, router raises ProviderUnavailableError."""
    router._cloud_provider = _FakeNemotronProvider(mode="quota")
    router._mlx_provider = _FakeMLXProvider(mode="fail")
    router.load(ModelSpec(model_id="nemotron", backend="nemotron", quantization="cloud",
                          estimated_ram_mb=0, max_context_tokens=4096))

    with pytest.raises(ProviderUnavailableError):
        req = GenerationRequest(messages=(ChatMessage(role="user", content="hi"),))
        router.generate(req)


@pytest.mark.unit
def test_router_cloud_cooldown_recovery(router):
    """After cooldown expires, cloud provider is tried again."""
    router._cloud_provider = _FakeNemotronProvider(mode="ok")
    router._mlx_provider = _FakeMLXProvider(mode="ok")
    router.load(ModelSpec(model_id="nemotron", backend="nemotron", quantization="cloud",
                          estimated_ram_mb=0, max_context_tokens=4096))

    req = GenerationRequest(messages=(ChatMessage(role="user", content="hi"),))
    response = router.generate(req)
    assert response.text == "Hello world"

    # Manually trigger cooldown
    router._cloud_until = threading.current_thread()._ident and __import__("time").monotonic() + 10
    assert router.cloud_in_cooldown

    # After cooldown (simulate by setting to past)
    router._cloud_until = 0
    assert not router.cloud_in_cooldown


@pytest.mark.unit
def test_router_local_model_uses_mlx(router):
    """Local model slugs use MLX provider even when cloud is enabled."""
    router._cloud_provider = _FakeNemotronProvider(mode="ok")
    router._mlx_provider = _FakeMLXProvider(mode="ok")
    router.load(ModelSpec(model_id="qwen2.5-1.5b-4bit", backend="mlx", quantization="4bit",
                          estimated_ram_mb=1400, max_context_tokens=4096))

    req = GenerationRequest(messages=(ChatMessage(role="user", content="hi"),))
    response = router.generate(req)
    assert response.text == "Local reply"


@pytest.mark.unit
def test_router_stream_fallback(router):
    """Stream generation falls back from cloud to MLX on error."""
    router._cloud_provider = _FakeNemotronProvider(mode="quota")
    router._mlx_provider = _FakeMLXProvider(mode="ok")
    router.load(ModelSpec(model_id="nemotron", backend="nemotron", quantization="cloud",
                          estimated_ram_mb=0, max_context_tokens=4096))

    chunks = list(router.stream_generate(
        GenerationRequest(messages=(ChatMessage(role="user", content="hi"),))
    ))
    assert len(chunks) == 1
    assert chunks[0].text == "Local reply"


@pytest.mark.unit
def test_router_disable_cloud(router):
    """disable_cloud() removes the cloud provider."""
    router.disable_cloud()
    assert not router.cloud_enabled
    assert router._cloud_provider is None


@pytest.mark.unit
def test_config_cloud_defaults():
    """Cloud config defaults to disabled."""
    cfg = load_config(
        env={"PRIME_DATA_DIR": "/tmp/d", "PRIME_LOG_DIR": "/tmp/l"}
    )
    assert cfg.ai.cloud_enabled is False
    assert cfg.ai.cloud_provider == "nemotron"
    assert cfg.ai.cloud_api_key_env == "PRIME_NEMOTRON_API_KEY"
    assert cfg.ai.cloud_cooldown_seconds == 300
    assert cfg.ai.cloud_timeout_seconds == 30
    assert cfg.ai.local_only is True  # Still enforced


@pytest.mark.unit
def test_config_cloud_from_env(tmp_path):
    """Cloud config can be overridden via environment variables."""
    cfg = load_config(
        env={
            "PRIME_DATA_DIR": str(tmp_path / "d"),
            "PRIME_LOG_DIR": str(tmp_path / "l"),
            "PRIME_CLOUD_ENABLED": "true",
            "PRIME_CLOUD_PROVIDER": "nemotron-h",
            "PRIME_CLOUD_COOLDOWN_SECONDS": "60",
            "PRIME_CLOUD_TIMEOUT_SECONDS": "10",
        }
    )
    assert cfg.ai.cloud_enabled is True
    assert cfg.ai.cloud_provider == "nemotron-h"
    assert cfg.ai.cloud_cooldown_seconds == 60
    assert cfg.ai.cloud_timeout_seconds == 10


@pytest.mark.unit
def test_nemotron_provider_memory_zero():
    """Nemotron provider reports zero local memory usage."""
    p = NemotronProvider(api_key_env="PRIME_TEST_KEY")
    report = p.memory_report()
    assert report.active_memory_mb == 0.0
    assert report.peak_memory_mb == 0.0
    assert report.backend == "nemotron"


@pytest.mark.unit
def test_nemotron_provider_not_loaded_without_key():
    """Nemotron provider is not loaded without API key."""
    p = NemotronProvider(api_key_env="PRIME_NONEXISTENT_KEY_XYZ")
    assert not p.is_loaded
    with pytest.raises(NemotronAuthError):
        p.initialize()

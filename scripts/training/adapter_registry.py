"""Adapter registry for versioned LoRA adapters.

Mirrors the ModelRegistry pattern (src/prime/intelligence/models/registry.py) with
path-traversal protection. Adapters are stored under a separate adapters directory
and versioned for rollback capability.

No adapter is loaded or fused at PRIME runtime until explicitly approved.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


class AdapterSecurityError(ValueError):
    """Raised when an adapter path or slug violates PRIME safety policy."""


@dataclass(frozen=True, slots=True)
class AdapterSpec:
    slug: str
    version: str
    base_model: str
    adapter_file: str  # e.g., "adapters.safetensors"
    config_file: str   # e.g., "adapter_config.json"
    training_iters: int
    dataset_size: int
    created_at: str


class AdapterRegistry:
    """Manages versioned LoRA adapters strictly inside the adapters directory."""

    def __init__(self, adapters_dir: Path) -> None:
        self._adapters_dir = adapters_dir
        self._adapters: dict[str, AdapterSpec] = {}

    @property
    def adapters_dir(self) -> Path:
        return self._adapters_dir

    def register(
        self,
        slug: str,
        version: str,
        base_model: str,
        training_iters: int,
        dataset_size: int,
        created_at: str,
    ) -> None:
        """Register a trained adapter version."""
        clean_slug = slug.strip()
        if not clean_slug:
            raise AdapterSecurityError("Adapter slug must be non-empty.")
        if "/" in clean_slug or "\\" in clean_slug or ".." in clean_slug:
            raise AdapterSecurityError(f"Invalid adapter slug path: {clean_slug!r}")
        if clean_slug in self._adapters:
            raise AdapterSecurityError(f"Adapter '{clean_slug}' already registered.")

        self._adapters[clean_slug] = AdapterSpec(
            slug=clean_slug,
            version=version,
            base_model=base_model,
            adapter_file="adapters.safetensors",
            config_file="adapter_config.json",
            training_iters=training_iters,
            dataset_size=dataset_size,
            created_at=created_at,
        )

    def get_spec(self, slug: str) -> AdapterSpec:
        clean = slug.strip()
        if clean not in self._adapters:
            raise AdapterSecurityError(f"Unknown or unregistered adapter slug: {slug!r}")
        return self._adapters[clean]

    def resolve_adapter_path(self, slug: str, version: str | None = None) -> Path:
        """Resolve adapter directory strictly inside adapters_dir."""
        spec = self.get_spec(slug)
        if version is not None and spec.version != version:
            raise AdapterSecurityError(
                f"Adapter '{slug}' version mismatch: expected {spec.version}, got {version}"
            )
        base = self._adapters_dir.resolve()
        candidate = (base / spec.slug).resolve()
        if candidate == base or not candidate.is_relative_to(base):
            raise AdapterSecurityError("Resolved adapter path escapes adapters directory.")
        return candidate

    def is_registered(self, slug: str) -> bool:
        try:
            self.get_spec(slug)
            return True
        except AdapterSecurityError:
            return False

    def list_adapters(self) -> tuple[AdapterSpec, ...]:
        return tuple(self._adapters.values())

    def unregister(self, slug: str) -> bool:
        """Unregister an adapter (does not delete files)."""
        clean = slug.strip()
        if clean in self._adapters:
            del self._adapters[clean]
            return True
        return False

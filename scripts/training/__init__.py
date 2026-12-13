"""PRIME synthetic training dataset pipeline (Phase 2).

All components are development-time only. No cloud inference is introduced into
PRIME's runtime. The Nemotron teacher gateway is used exclusively for synthetic
dataset generation, subject to hard spending limits.
"""

__all__ = [
    "dataset_schema",
    "contracts",
    "cost_tracker",
    "validate_dataset",
    "deduplicate_dataset",
    "generate_dataset",
    "adapter_registry",
]

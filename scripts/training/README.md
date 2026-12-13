# PRIME Training Pipeline — Phase 2 Design

This directory contains the synthetic training dataset pipeline for PRIME's
LoRA fine-tuning. All components are **development-time only**. PRIME's runtime
remains strictly local (100% MLX, no cloud inference).

## Architecture

- **Teacher:** NVIDIA Nemotron 3.5 Super VL 120B via local LiteLLM gateway
  (`http://127.0.0.1:4000`). Used exclusively for synthetic dataset generation.
- **Student:** Local Qwen2.5-1.5B-4bit (MLX, 4-bit quantized).
- **Training:** mlx-lm v0.32.2 LoRA fine-tuning (r=8, 4-bit compatible).
- **Runtime:** Zero changes. Adapter can be fused into base model or loaded via
  `adapter_path` parameter. No cloud code path in PRIME.

## Directory Layout

```
scripts/training/
├── __init__.py              # Package exports
├── dataset_schema.json      # Versioned JSON Schema (v1.0.0) for training records
├── dataset_schema.md        # Human-readable schema documentation
├── contracts.py             # PRIME tool contract registry (from source)
├── cost_tracker.py          # Nemotron API spending-limit enforcement
├── validate_dataset.py      # Schema + contract + privacy validation
├── deduplicate_dataset.py   # SHA-256 dedup + train/eval leakage detection
├── generate_dataset.py      # Generation script (dry-run / pilot / full modes)
├── train_config.yaml        # LoRA training configuration (mlx-lm v0.32.2)
├── adapter_registry.py      # Versioned adapter registry with path safety
├── eval_dataset.jsonl       # Held-out evaluation dataset placeholder
├── output/                  # Generated datasets (created at runtime)
│   ├── train_pilot.jsonl
│   ├── eval_pilot.jsonl
│   └── cost_summary.json
└── adapters/                # Trained LoRA adapters (created at runtime)
```

## Spending Limits (Hard Caps)

| Mode | Cap | Records |
|------|-----|---------|
| Dry-run | $0 (no API calls) | N/A |
| Pilot | $1.00 | 100 train + 30 eval |
| Full | $4.00 | 2,000 train + 300 eval |

Pricing basis: Nemotron 3.5 Super VL 120B via LiteLLM — Input $0.60/1M, Output $1.20/1M.
Estimated pilot cost: ~$0.50. Estimated full cost: ~$4.00.

## Usage

```bash
# Dry-run: validate pipeline, estimate cost, no API calls
python scripts/training/generate_dataset.py --dry-run

# Pilot: generate 100 train + 30 eval under $1 cap
python scripts/training/generate_dataset.py --pilot

# Full: generate 2,000 train + 300 eval under $4 cap
python scripts/training/generate_dataset.py --full
```

## Validation

The pipeline validates every record against:
1. JSON Schema (`dataset_schema.json`)
2. PRIME tool contract registry (`contracts.py`) — no nonexistent tools
3. Privacy rules — no PII, no credentials, no real personal facts
4. Deduplication — SHA-256 exact match + Jaccard near-duplicate
5. Train/eval leakage — zero content hash overlap

## Testing

Run from the PRIME project root:

```bash
.venv/bin/python -m pytest tests/unit/test_training_*.py -v
```

## Phase 3 (Pending Approval)

LoRA fine-tuning has NOT been started. When approved:
1. Scale dataset to 2,000 records
2. Train LoRA on Qwen2.5-1.5B-4bit via `mlx_lm.tuner.train`
3. Evaluate base vs. trained on held-out eval set
4. Fuse adapter or integrate via `adapter_path`
5. Version and rollback via `adapter_registry.py`

No existing model weights will be overwritten. Qwen3-1.7B remains untouched.

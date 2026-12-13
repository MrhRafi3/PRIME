"""Dataset deduplication and train/eval leakage detection.

Uses SHA-256 content hashing to detect exact duplicates and near-duplicate
detection based on conversation content similarity. Prevents evaluation
records from leaking into training data.
"""

from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Simple character-level Jaccard similarity for near-duplicate detection
# without pulling in heavy NLP dependencies.


def _content_sha256(record: dict[str, Any]) -> str:
    conv = record.get("conversation", [])
    text = record.get("system", "") + "\n".join(
        m.get("content", "") for m in conv if isinstance(m, dict)
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest().lower()


def _jaccard_similarity(text_a: str, text_b: str) -> float:
    """Character 5-gram Jaccard similarity between two strings."""
    def grams(text: str) -> set[str]:
        text = text.lower()
        return {text[i:i + 5] for i in range(max(0, len(text) - 4))}
    ga = grams(text_a)
    gb = grams(text_b)
    if not ga or not gb:
        return 0.0
    intersection = len(ga & gb)
    union = len(ga | gb)
    return intersection / union if union > 0 else 0.0


@dataclass
class DedupResult:
    kept: list[dict[str, Any]]
    removed: list[dict[str, Any]]
    removed_reasons: list[str]
    total_input: int
    total_kept: int
    total_removed: int


@dataclass
class LeakageCheckResult:
    leaked: bool
    leaked_records: list[dict[str, Any]]
    training_hashes: set[str]
    eval_hashes: set[str]
    overlap: set[str]


def deduplicate(
    records: list[dict[str, Any]],
    *,
    near_dup_threshold: float = 0.90,
) -> DedupResult:
    """Remove exact and near-duplicate records.

    Exact duplicates: identical SHA-256 of system+conversation content.
    Near duplicates: Jaccard similarity above threshold on content grams.
    """
    seen_hashes: set[str] = set()
    kept: list[dict[str, Any]] = []
    removed: list[dict[str, Any]] = []
    reasons: list[str] = []

    for record in records:
        rec_hash = _content_sha256(record)
        if rec_hash in seen_hashes:
            removed.append(record)
            reasons.append("exact_duplicate")
            continue

        # Near-duplicate check against already-kept records
        is_near_dup = False
        rec_text = record.get("system", "") + "\n".join(
            m.get("content", "") for m in record.get("conversation", []) if isinstance(m, dict)
        )
        for kept_rec in kept:
            kept_text = kept_rec.get("system", "") + "\n".join(
                m.get("content", "") for m in kept_rec.get("conversation", []) if isinstance(m, dict)
            )
            sim = _jaccard_similarity(rec_text, kept_text)
            if sim >= near_dup_threshold:
                removed.append(record)
                reasons.append(f"near_duplicate (similarity={sim:.2f})")
                is_near_dup = True
                break

        if not is_near_dup:
            seen_hashes.add(rec_hash)
            kept.append(record)

    return DedupResult(
        kept=kept,
        removed=removed,
        removed_reasons=reasons,
        total_input=len(records),
        total_kept=len(kept),
        total_removed=len(removed),
    )


def check_leakage(
    training_records: list[dict[str, Any]],
    eval_records: list[dict[str, Any]],
    *,
    near_dup_threshold: float = 0.90,
) -> LeakageCheckResult:
    """Check that eval records do not overlap with training records.

    Exact match: same SHA-256 content hash.
    Near match: Jaccard similarity above threshold.
    """
    training_hashes = {_content_sha256(r) for r in training_records}
    eval_hashes = {_content_sha256(r) for r in eval_records}

    exact_overlap = training_hashes & eval_hashes

    leaked_records: list[dict[str, Any]] = []
    for rec in eval_records:
        rec_hash = _content_sha256(rec)
        if rec_hash in exact_overlap:
            leaked_records.append(rec)
            continue

        # Near-duplicate check against training
        rec_text = rec.get("system", "") + "\n".join(
            m.get("content", "") for m in rec.get("conversation", []) if isinstance(m, dict)
        )
        for train_rec in training_records:
            train_text = train_rec.get("system", "") + "\n".join(
                m.get("content", "") for m in train_rec.get("conversation", []) if isinstance(m, dict)
            )
            sim = _jaccard_similarity(rec_text, train_text)
            if sim >= near_dup_threshold:
                leaked_records.append(rec)
                break

    return LeakageCheckResult(
        leaked=len(leaked_records) > 0,
        leaked_records=leaked_records,
        training_hashes=training_hashes,
        eval_hashes=eval_hashes,
        overlap=exact_overlap,
    )


def load_jsonl(path: Path | str) -> list[dict[str, Any]]:
    """Load records from a JSONL file, skipping blank lines."""
    records: list[dict[str, Any]] = []
    path = Path(path)
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                print(f"Warning: skipping invalid JSON at {path}:{line_no}: {exc}", file=sys.stderr)
    return records


def write_jsonl(records: list[dict[str, Any]], path: Path | str) -> None:
    """Write records to a JSONL file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

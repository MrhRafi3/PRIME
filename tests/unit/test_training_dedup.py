"""Unit tests for PRIME training dataset deduplication and train/eval leakage detection.

Tests that deduplicate_dataset.py correctly:
- Removes exact duplicates (SHA-256 content hash)
- Removes near-duplicates (Jaccard similarity above threshold)
- Detects train/eval leakage (exact and near overlap)
- Preserves unique records
"""

from __future__ import annotations

from pathlib import Path

import sys

TRAINING_DIR = Path(__file__).resolve().parents[2] / "scripts" / "training"
if str(TRAINING_DIR) not in sys.path:
    sys.path.insert(0, str(TRAINING_DIR))

from deduplicate_dataset import deduplicate, check_leakage, load_jsonl, write_jsonl  # noqa: E402


def _make_record(rec_id: str, user_text: str, assistant_text: str, category: str = "tool_selection") -> dict:
    return {
        "id": rec_id,
        "category": category,
        "system": "You are PRIME.",
        "conversation": [
            {"role": "user", "content": user_text},
            {"role": "assistant", "content": assistant_text},
        ],
        "quality_score": 0.95,
        "synthetic": True,
        "teacher_model": "nvidia/nemotron-3.5-super-vl-120b-a12b",
        "student_model": "qwen2.5-1.5b-4bit",
        "metadata": {
            "difficulty": "easy",
            "requires_tool": False,
            "requires_confirmation": False,
            "estimated_input_tokens": 10,
            "estimated_output_tokens": 10,
            "tags": [category],
            "generated_at": "2026-01-15T10:30:00Z",
        },
    }


def test_exact_duplicate_removed():
    rec1 = _make_record("syn-train-000001", "Hello", "Hi there.")
    rec2 = _make_record("syn-train-000002", "Hello", "Hi there.")  # same content, different id

    result = deduplicate([rec1, rec2])
    assert result.total_input == 2
    assert result.total_kept == 1
    assert result.total_removed == 1
    assert result.removed_reasons[0] == "exact_duplicate"


def test_unique_records_preserved():
    rec1 = _make_record("syn-train-000001", "What is 2+2?", "The answer is 4.")
    rec2 = _make_record("syn-train-000002", "What is 3+3?", "The answer is 6.")

    result = deduplicate([rec1, rec2])
    assert result.total_input == 2
    assert result.total_kept == 2
    assert result.total_removed == 0


def test_near_duplicate_removed():
    rec1 = _make_record(
        "syn-train-000001",
        "What is the capital of France? Please tell me.",
        "The capital of France is Paris.",
    )
    rec2 = _make_record(
        "syn-train-000002",
        "What is the capital of France? Please tell me now.",
        "The capital of France is Paris.",
    )

    result = deduplicate([rec1, rec2], near_dup_threshold=0.50)
    assert result.total_removed >= 1
    assert "near_duplicate" in result.removed_reasons[0]


def test_dedup_returns_kept_and_removed():
    rec1 = _make_record("syn-train-000001", "A", "B")
    rec2 = _make_record("syn-train-000002", "C", "D")

    result = deduplicate([rec1, rec2])
    assert len(result.kept) == 2
    assert len(result.removed) == 0
    assert result.total_kept == 2
    assert result.total_removed == 0


def test_train_eval_leakage_exact_overlap():
    train_rec = _make_record("syn-train-000001", "Secret training content", "Secret response")
    eval_rec = _make_record("syn-eval-000001", "Secret training content", "Secret response")  # identical

    result = check_leakage([train_rec], [eval_rec])
    assert result.leaked is True
    assert len(result.overlap) == 1
    assert len(result.leaked_records) == 1


def test_train_eval_no_leakage():
    train_rec = _make_record("syn-train-000001", "Training content A", "Response A")
    eval_rec = _make_record("syn-eval-000001", "Evaluation content B", "Response B")

    result = check_leakage([train_rec], [eval_rec])
    assert result.leaked is False
    assert len(result.overlap) == 0
    assert len(result.leaked_records) == 0


def test_train_eval_near_duplicate_leakage():
    train_rec = _make_record(
        "syn-train-000001",
        "What is the weather like today in synthetic city?",
        "It is sunny in synthetic city.",
    )
    eval_rec = _make_record(
        "syn-eval-000001",
        "What is the weather like today in synthetic city?",  # identical content
        "It is sunny in synthetic city.",
    )

    result = check_leakage([train_rec], [eval_rec], near_dup_threshold=0.90)
    assert result.leaked is True


def test_load_jsonl_skips_blank_lines(tmp_path: Path):
    p = tmp_path / "test.jsonl"
    p.write_text(
        '{"id": "a"}\n\n{"id": "b"}\n   \n{"id": "c"}\n',
        encoding="utf-8",
    )
    records = load_jsonl(p)
    assert len(records) == 3
    assert [r["id"] for r in records] == ["a", "b", "c"]


def test_write_jsonl_roundtrip(tmp_path: Path):
    p = tmp_path / "out.jsonl"
    records = [
        _make_record("syn-train-000001", "A", "B"),
        _make_record("syn-train-000002", "C", "D"),
    ]
    write_jsonl(records, p)
    loaded = load_jsonl(p)
    assert len(loaded) == 2
    assert loaded[0]["id"] == "syn-train-000001"
    assert loaded[1]["id"] == "syn-train-000002"

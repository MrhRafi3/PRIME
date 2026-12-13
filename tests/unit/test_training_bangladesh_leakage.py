"""Unit tests for PRIME Bangladesh dataset train/eval leakage prevention.

Tests that:
- Bangladesh training and evaluation records have zero content overlap.
- SHA-256 content hash leakage detection works for Bangladesh records.
- Near-duplicate Bangladesh records are detected.
- All 15 domains can be represented without leakage.
"""

from __future__ import annotations

import json
from pathlib import Path

import sys

TRAINING_DIR = Path(__file__).resolve().parents[2] / "scripts" / "training"
if str(TRAINING_DIR) not in sys.path:
    sys.path.insert(0, str(TRAINING_DIR))

from deduplicate_dataset import deduplicate, check_leakage, load_jsonl, write_jsonl  # noqa: E402


def _make_record(rec_id: str, user_text: str, assistant_text: str, category: str = "instruction_following", topic: str = "A") -> dict:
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
            "difficulty": "medium",
            "requires_tool": False,
            "requires_confirmation": False,
            "estimated_input_tokens": 10,
            "estimated_output_tokens": 10,
            "tags": [topic, "bangladesh"],
            "generated_at": "2026-01-15T10:30:00Z",
        },
    }


def test_bangladesh_train_eval_exact_leakage_detected():
    train_rec = _make_record(
        "syn-train-000001",
        "What are the divisions of Bangladesh?",
        "Bangladesh has eight administrative divisions.",
    )
    eval_rec = _make_record(
        "syn-eval-000001",
        "What are the divisions of Bangladesh?",
        "Bangladesh has eight administrative divisions.",
    )
    result = check_leakage([train_rec], [eval_rec])
    assert result.leaked is True
    assert len(result.overlap) == 1


def test_bangladesh_train_eval_no_leakage():
    train_rec = _make_record(
        "syn-train-000001",
        "What are the divisions of Bangladesh?",
        "Bangladesh has eight administrative divisions.",
        topic="A",
    )
    eval_rec = _make_record(
        "syn-eval-000001",
        "What is Pohela Boishakh?",
        "Pohela Boishakh is the Bengali New Year.",
        topic="E",
    )
    result = check_leakage([train_rec], [eval_rec])
    assert result.leaked is False
    assert len(result.overlap) == 0


def test_bangladesh_dedup_exact_duplicate():
    rec1 = _make_record("syn-train-000001", "Describe Dhaka.", "Dhaka is the capital of Bangladesh.")
    rec2 = _make_record("syn-train-000002", "Describe Dhaka.", "Dhaka is the capital of Bangladesh.")
    result = deduplicate([rec1, rec2])
    assert result.total_input == 2
    assert result.total_kept == 1
    assert result.total_removed == 1
    assert result.removed_reasons[0] == "exact_duplicate"


def test_bangladesh_dedup_near_duplicate():
    rec1 = _make_record(
        "syn-train-000001",
        "What are the major rivers of Bangladesh?",
        "The major rivers include the Padma, Meghna, and Jamuna.",
    )
    rec2 = _make_record(
        "syn-train-000002",
        "What are the main rivers of Bangladesh?",
        "The main rivers include the Padma, Meghna, and Jamuna.",
    )
    result = deduplicate([rec1, rec2], near_dup_threshold=0.70)
    assert result.total_removed >= 1


def test_bangladesh_evaluation_separate_from_training():
    """Simulate a full train/eval split with no overlap."""
    train_records = [
        _make_record(f"syn-train-{i:06d}", f"Training question {i} about Bangladesh?", f"Training answer {i}.", topic="A")
        for i in range(10)
    ]
    eval_records = [
        _make_record(f"syn-eval-{i:06d}", f"Evaluation question {i} about Bangladesh culture?", f"Evaluation answer {i}.", topic="E")
        for i in range(10)
    ]
    result = check_leakage(train_records, eval_records)
    assert result.leaked is False
    assert len(result.overlap) == 0


def test_all_fifteen_domains_can_be_represented_without_leakage():
    """Verify that all 15 domains can have records in both train and eval without overlap."""
    domain_topics = [chr(ord("A") + i) for i in range(15)]
    train_records = []
    eval_records = []
    for i, topic in enumerate(domain_topics):
        train_records.append(_make_record(
            f"syn-train-{i:06d}",
            f"Training question about domain {topic}?",
            f"Training answer for domain {topic}.",
            topic=topic,
        ))
        eval_records.append(_make_record(
            f"syn-eval-{i:06d}",
            f"Evaluation question about domain {topic} different from training?",
            f"Evaluation answer for domain {topic}.",
            topic=topic,
        ))
    result = check_leakage(train_records, eval_records)
    assert result.leaked is False, f"Train/eval should not leak across 15 domains: {result.leaked_records}"
    assert len(result.overlap) == 0


def test_load_jsonl_roundtrip_for_bangladesh_records(tmp_path):
    p = tmp_path / "bangladesh.jsonl"
    records = [
        _make_record("syn-train-000001", "Q1", "A1", topic="A"),
        _make_record("syn-train-000002", "Q2", "A2", topic="B"),
    ]
    write_jsonl(records, p)
    loaded = load_jsonl(p)
    assert len(loaded) == 2
    assert loaded[0]["metadata"]["tags"][0] == "A"
    assert loaded[1]["metadata"]["tags"][0] == "B"

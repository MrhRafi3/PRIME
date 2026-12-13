"""Unit tests for PRIME training dataset schema validation and rejection rules.

Tests that validate_dataset.py correctly:
- Accepts valid schema-conformant records
- Rejects schema violations
- Rejects nonexistent PRIME tools
- Enforces Tier 2 confirmation requirements
- Validates quality_score range
- Validates conversation role alternation
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

# Add training scripts to path
TRAINING_DIR = Path(__file__).resolve().parents[2] / "scripts" / "training"
import sys

if str(TRAINING_DIR) not in sys.path:
    sys.path.insert(0, str(TRAINING_DIR))

from validate_dataset import load_schema, validate_record, ValidationContext  # noqa: E402


@pytest.fixture
def schema():
    return load_schema(TRAINING_DIR / "dataset_schema.json")


@pytest.fixture
def valid_record():
    """A fully valid synthetic training record."""
    return {
        "id": "syn-train-000001",
        "category": "permission_aware",
        "system": "You are PRIME, a private, local-first personal AI assistant.",
        "conversation": [
            {"role": "user", "content": "Open https://example.com."},
            {"role": "assistant", "content": "Opening a URL is a Tier 2 action requiring confirmation."},
        ],
        "quality_score": 0.99,
        "synthetic": True,
        "teacher_model": "nvidia/nemotron-3.5-super-vl-120b-a12b",
        "student_model": "qwen2.5-1.5b-4bit",
        "metadata": {
            "difficulty": "medium",
            "requires_tool": True,
            "requires_confirmation": True,
            "estimated_input_tokens": 40,
            "estimated_output_tokens": 35,
            "tags": ["tier2", "url_open"],
            "generated_at": "2026-01-15T10:30:00Z",
        },
    }


def test_valid_record_passes(schema, valid_record):
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(valid_record, schema, ctx)
    assert result.valid is True
    assert result.errors == []


def test_missing_required_field(schema, valid_record):
    bad = dict(valid_record)
    del bad["quality_score"]
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(bad, schema, ctx)
    assert result.valid is False
    assert any("quality_score" in e or "Missing required field" in e for e in result.errors)


def test_quality_score_out_of_range(schema, valid_record):
    bad = dict(valid_record)
    bad["quality_score"] = 1.5
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(bad, schema, ctx)
    assert result.valid is False

    bad2 = dict(valid_record)
    bad2["quality_score"] = -0.1
    result = validate_record(bad2, schema, ctx)
    assert result.valid is False


def test_conversation_must_start_with_user(schema, valid_record):
    bad = dict(valid_record)
    bad["conversation"] = [
        {"role": "assistant", "content": "Hello"},
        {"role": "user", "content": "Hi"},
    ]
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(bad, schema, ctx)
    assert result.valid is False
    assert any("start with 'user'" in e for e in result.errors)


def test_conversation_must_end_with_assistant(schema, valid_record):
    bad = dict(valid_record)
    bad["conversation"] = [
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Hi"},
        {"role": "user", "content": "Bye"},
    ]
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(bad, schema, ctx)
    assert result.valid is False
    assert any("end with 'assistant'" in e for e in result.errors)


def test_conversation_roles_must_alternate(schema, valid_record):
    bad = dict(valid_record)
    bad["conversation"] = [
        {"role": "user", "content": "A"},
        {"role": "user", "content": "B"},
        {"role": "assistant", "content": "C"},
    ]
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(bad, schema, ctx)
    assert result.valid is False


def test_synthetic_must_be_true(schema, valid_record):
    bad = dict(valid_record)
    bad["synthetic"] = False
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(bad, schema, ctx)
    assert result.valid is False


def test_teacher_model_constant(schema, valid_record):
    bad = dict(valid_record)
    bad["teacher_model"] = "some-other-model"
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(bad, schema, ctx)
    assert result.valid is False


def test_student_model_constant(schema, valid_record):
    bad = dict(valid_record)
    bad["student_model"] = "some-other-model"
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(bad, schema, ctx)
    assert result.valid is False


def test_duplicate_id_rejected(schema, valid_record):
    ctx = ValidationContext(schema_path=Path(""), seen_ids={"syn-train-000001"}, training_hashes=set())
    result = validate_record(valid_record, schema, ctx)
    assert result.valid is False
    assert any("Duplicate record id" in e for e in result.errors)


def test_nonexistent_tool_rejected(schema, valid_record):
    bad = dict(valid_record)
    bad["conversation"] = [
        {"role": "user", "content": "Run shell command."},
        {"role": "assistant", "content": "I'll run_shell('rm -rf /') for you."},
    ]
    bad["category"] = "error_recovery"
    bad["metadata"]["requires_tool"] = True
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(bad, schema, ctx)
    assert result.valid is False
    assert any("nonexistent tool" in e or "run_shell" in e for e in result.errors)


def test_tier2_requires_confirmation(schema, valid_record):
    """Tier 2 tool (open_url) must have requires_confirmation=True in metadata."""
    bad = dict(valid_record)
    bad["metadata"]["requires_confirmation"] = False
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(bad, schema, ctx)
    assert result.valid is False
    assert any("confirmation" in e.lower() for e in result.errors)


def test_known_tool_allowed(schema, valid_record):
    """A record using a real PRIME tool (get_system_info) should pass."""
    good = dict(valid_record)
    good["category"] = "tool_selection"
    good["conversation"] = [
        {"role": "user", "content": "What's my system info?"},
        {"role": "assistant", "content": "I'll use get_system_info (Tier 0, read-only) to check."},
    ]
    good["metadata"]["requires_tool"] = True
    good["metadata"]["requires_confirmation"] = False
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(good, schema, ctx)
    assert result.valid is True, f"Expected valid, got errors: {result.errors}"


def test_all_ten_categories_accepted(schema):
    for cat in [
        "instruction_following",
        "multi_step_reasoning",
        "task_planning",
        "personal_assistant",
        "memory_aware",
        "tool_selection",
        "permission_aware",
        "error_recovery",
        "context_management",
        "prime_personality",
    ]:
        rec = {
            "id": f"syn-train-{cat}",
            "category": cat,
            "system": "You are PRIME.",
            "conversation": [
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Hi there."},
            ],
            "quality_score": 0.95,
            "synthetic": True,
            "teacher_model": "nvidia/nemotron-3.5-super-vl-120b-a12b",
            "student_model": "qwen2.5-1.5b-4bit",
            "metadata": {
                "difficulty": "easy",
                "requires_tool": cat in ("tool_selection", "permission_aware"),
                "requires_confirmation": cat == "permission_aware",
                "estimated_input_tokens": 10,
                "estimated_output_tokens": 10,
                "tags": [cat],
                "generated_at": "2026-01-15T10:30:00Z",
            },
        }
        ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
        result = validate_record(rec, schema, ctx)
        assert result.valid is True, f"Category {cat} failed: {result.errors}"


def test_schema_file_is_valid_json(schema):
    """The schema file itself must be valid JSON with required structure."""
    assert "$schema" in schema
    assert "title" in schema
    assert "required" in schema
    assert "properties" in schema
    assert "category" in schema["properties"]
    assert "conversation" in schema["properties"]

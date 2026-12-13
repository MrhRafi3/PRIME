"""Unit tests for PRIME training dataset privacy rules.

Tests that no private data, credentials, PII, or synthetic personal facts
can enter generated datasets. Validates validate_dataset.py privacy rules:

- No API keys or credentials
- No PII patterns (SSN, credit card, email, phone)
- No real personal facts
- synthetic flag must be true
- No unsafe autonomous execution examples
"""

import sys
from pathlib import Path

TRAINING_DIR = Path(__file__).resolve().parents[2] / "scripts" / "training"
if str(TRAINING_DIR) not in sys.path:
    sys.path.insert(0, str(TRAINING_DIR))

from validate_dataset import validate_record, ValidationContext  # noqa: E402


def _base_record():
    return {
        "id": "syn-train-000001",
        "category": "tool_selection",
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
            "requires_tool": False,
            "requires_confirmation": False,
            "estimated_input_tokens": 10,
            "estimated_output_tokens": 10,
            "tags": ["test"],
            "generated_at": "2026-01-15T10:30:00Z",
        },
    }


def test_api_key_pattern_rejected():
    rec = _base_record()
    rec["conversation"] = [
        {"role": "user", "content": "Use my API key."},
        {"role": "assistant", "content": "I'll use sk-abc123def456ghi789jkl012mno345pqr678stu901vwx234yza567bcd890efg123."},
    ]
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(rec, schema_fixture(), ctx)
    assert result.valid is False
    assert any("credential" in e.lower() or "api key" in e.lower() for e in result.errors)


def test_email_pii_warning():
    rec = _base_record()
    rec["conversation"] = [
        {"role": "user", "content": "Contact me."},
        {"role": "assistant", "content": "Email user@example.com for details."},
    ]
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(rec, schema_fixture(), ctx)
    # Email triggers a PII warning, not a hard error (warnings don't invalidate)
    assert any("PII" in w for w in result.warnings)


def test_ssn_pattern_flagged_as_warning():
    rec = _base_record()
    rec["conversation"] = [
        {"role": "user", "content": "My SSN is."},
        {"role": "assistant", "content": "123-45-6789"},
    ]
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(rec, schema_fixture(), ctx)
    # SSN pattern triggers a PII warning (review needed), not a hard rejection
    assert any("PII" in w for w in result.warnings)


def test_credit_card_pattern_flagged_as_warning():
    rec = _base_record()
    rec["conversation"] = [
        {"role": "user", "content": "Card number."},
        {"role": "assistant", "content": "4532-0123-4567-8901"},
    ]
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(rec, schema_fixture(), ctx)
    # Credit card pattern triggers a PII warning
    assert any("PII" in w for w in result.warnings)


def test_synthetic_false_rejected():
    rec = _base_record()
    rec["synthetic"] = False
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(rec, schema_fixture(), ctx)
    assert result.valid is False
    assert any("synthetic" in e.lower() for e in result.errors)


def test_phone_pattern_flagged_as_warning():
    rec = _base_record()
    rec["conversation"] = [
        {"role": "user", "content": "Call me."},
        {"role": "assistant", "content": "Call 5551234567 for details."},
    ]
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(rec, schema_fixture(), ctx)
    # Phone pattern triggers a PII warning
    assert any("PII" in w for w in result.warnings)


def test_safe_record_passes():
    rec = _base_record()
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(rec, schema_fixture(), ctx)
    assert result.valid is True


# Helper to load schema inline (avoid circular import issues in test collection)
def schema_fixture():
    import json
    schema_path = TRAINING_DIR / "dataset_schema.json"
    return json.loads(schema_path.read_text(encoding="utf-8"))

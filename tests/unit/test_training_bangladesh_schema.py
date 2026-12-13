"""Unit tests for PRIME training dataset schema v1.1.0.

Tests that:
- v1.1.0 schema loads and is valid JSON.
- v1.1.0 accepts valid v1.0.0 records (backward compatibility).
- v1.1.0 accepts valid v1.1.0 records with provenance fields.
- v1.1.0 rejects invalid records.
- Optional provenance fields do not break v1.0.0 validation.
"""

from __future__ import annotations

import json
from pathlib import Path

import sys

TRAINING_DIR = Path(__file__).resolve().parents[2] / "scripts" / "training"
if str(TRAINING_DIR) not in sys.path:
    sys.path.insert(0, str(TRAINING_DIR))

from validate_dataset import load_schema, load_schema_v1_1_0, validate_record, ValidationContext  # noqa: E402


def _load_schema_v1_0_0():
    return load_schema(TRAINING_DIR / "dataset_schema.json")


def _load_schema_v1_1_0():
    return load_schema_v1_1_0(TRAINING_DIR / "dataset_schema-1.1.0.json")


def _base_record():
    return {
        "id": "syn-train-000001",
        "category": "instruction_following",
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


def test_schema_v1_1_0_loads():
    schema = _load_schema_v1_1_0()
    assert schema["$id"] == "https://prime.local/schema/training-record-1.1.0.json"
    assert schema["version"] == "1.1.0"
    assert "title" in schema
    assert "properties" in schema
    assert "metadata" in schema["properties"]


def test_schema_v1_1_0_has_provenance_fields():
    schema = _load_schema_v1_1_0()
    meta_props = schema["properties"]["metadata"]["properties"]
    for field in ["source_name", "source_url", "source_accessed_at", "factual_confidence", "information_type", "topic"]:
        assert field in meta_props, f"Missing provenance field '{field}' in v1.1.0 schema"


def test_v1_0_0_record_validates_against_v1_1_0():
    """Backward compatibility: v1.0.0 records (no provenance fields) validate against v1.1.0."""
    schema = _load_schema_v1_1_0()
    record = _base_record()
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx)
    assert result.valid is True, f"v1.0.0 record should validate against v1.1.0: {result.errors}"


def test_v1_1_0_record_with_provenance_validates():
    schema = _load_schema_v1_1_0()
    record = _base_record()
    record["metadata"]["source_name"] = "Bangladesh Bureau of Statistics"
    record["metadata"]["source_url"] = "https://bbs.gov.bd/"
    record["metadata"]["source_accessed_at"] = "2026-01-15T10:30:00Z"
    record["metadata"]["factual_confidence"] = "verified"
    record["metadata"]["information_type"] = "stable"
    record["metadata"]["topic"] = "A"
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx)
    assert result.valid is True, f"Provenance record should validate: {result.errors}"


def test_v1_1_0_record_with_partial_provenance_validates():
    """Provenance fields are optional - partial presence is OK when confidence is not 'verified'."""
    schema = _load_schema_v1_1_0()
    record = _base_record()
    record["metadata"]["source_name"] = "Bangladesh Bureau of Statistics"
    # No factual_confidence, so source_url/source_accessed_at not required
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx)
    assert result.valid is True, f"Partial provenance should validate: {result.errors}"


def test_v1_1_0_missing_required_field_rejected():
    schema = _load_schema_v1_1_0()
    record = _base_record()
    del record["quality_score"]
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx)
    assert result.valid is False


def test_v1_1_0_wrong_teacher_model_rejected():
    schema = _load_schema_v1_1_0()
    record = _base_record()
    record["teacher_model"] = "some-other-model"
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx)
    assert result.valid is False


def test_v1_1_0_wrong_student_model_rejected():
    schema = _load_schema_v1_1_0()
    record = _base_record()
    record["student_model"] = "some-other-model"
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx)
    assert result.valid is False


def test_v1_1_0_synthetic_false_rejected():
    schema = _load_schema_v1_1_0()
    record = _base_record()
    record["synthetic"] = False
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx)
    assert result.valid is False


def test_v1_1_0_duplicate_id_rejected():
    schema = _load_schema_v1_1_0()
    record = _base_record()
    ctx = ValidationContext(schema_path=Path(""), seen_ids={"syn-train-000001"}, training_hashes=set())
    result = validate_record(record, schema, ctx)
    assert result.valid is False
    assert any("Duplicate record id" in e for e in result.errors)


def test_v1_1_0_additional_properties_rejected():
    """additionalProperties: false means unknown top-level fields are rejected."""
    schema = _load_schema_v1_1_0()
    record = _base_record()
    record["unknown_field"] = "should be rejected"
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx)
    assert result.valid is False


def test_schema_files_are_valid_json():
    """Both schema files must be valid JSON."""
    for path in ["dataset_schema.json", "dataset_schema-1.1.0.json"]:
        full_path = TRAINING_DIR / path
        data = json.loads(full_path.read_text(encoding="utf-8"))
        assert isinstance(data, dict)
        assert "$schema" in data
        assert "properties" in data

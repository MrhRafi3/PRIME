"""Unit tests for PRIME training dataset provenance validation (schema v1.1.0).

Tests that:
- factual_confidence="verified" requires source_name, source_url, source_accessed_at.
- factual_confidence other than "verified" does not require source fields.
- source_url must use http/https scheme.
- Missing provenance fields with verified confidence are rejected.
- Existing v1.0.0 records (no provenance) still validate.
"""

from __future__ import annotations

import json
from pathlib import Path

import sys

TRAINING_DIR = Path(__file__).resolve().parents[2] / "scripts" / "training"
if str(TRAINING_DIR) not in sys.path:
    sys.path.insert(0, str(TRAINING_DIR))

from validate_dataset import load_schema_v1_1_0, validate_record, validate_provenance, ValidationContext  # noqa: E402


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


def _schema():
    return load_schema_v1_1_0()


def test_verified_confidence_requires_all_source_fields():
    schema = _schema()
    record = _base_record()
    record["metadata"]["factual_confidence"] = "verified"
    # Missing all source fields
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx, enable_provenance=True)
    assert result.valid is False
    assert any("source_name" in e and "source_url" in e and "source_accessed_at" in e for e in result.errors)


def test_verified_confidence_with_all_source_fields_passes():
    schema = _schema()
    record = _base_record()
    record["metadata"]["factual_confidence"] = "verified"
    record["metadata"]["source_name"] = "Bangladesh Bureau of Statistics"
    record["metadata"]["source_url"] = "https://bbs.gov.bd/"
    record["metadata"]["source_accessed_at"] = "2026-01-15T10:30:00Z"
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx, enable_provenance=True)
    assert result.valid is True, f"Expected valid: {result.errors}"


def test_estimate_confidence_does_not_require_sources():
    schema = _schema()
    record = _base_record()
    record["metadata"]["factual_confidence"] = "estimate"
    # No source fields - should still pass provenance check
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx, enable_provenance=True)
    assert result.valid is True, f"Expected valid for estimate: {result.errors}"


def test_interpretation_confidence_does_not_require_sources():
    schema = _schema()
    record = _base_record()
    record["metadata"]["factual_confidence"] = "interpretation"
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx, enable_provenance=True)
    assert result.valid is True, f"Expected valid for interpretation: {result.errors}"


def test_uncertain_confidence_does_not_require_sources():
    schema = _schema()
    record = _base_record()
    record["metadata"]["factual_confidence"] = "uncertain"
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx, enable_provenance=True)
    assert result.valid is True, f"Expected valid for uncertain: {result.errors}"


def test_no_confidence_field_does_not_require_sources():
    schema = _schema()
    record = _base_record()
    # No factual_confidence at all
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx, enable_provenance=True)
    assert result.valid is True, f"Expected valid without confidence field: {result.errors}"


def test_source_url_must_be_http_or_https():
    schema = _schema()
    record = _base_record()
    record["metadata"]["factual_confidence"] = "verified"
    record["metadata"]["source_name"] = "Test Source"
    record["metadata"]["source_url"] = "ftp://example.com/"
    record["metadata"]["source_accessed_at"] = "2026-01-15T10:30:00Z"
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx, enable_provenance=True)
    assert result.valid is False
    assert any("source_url" in e.lower() for e in result.errors)


def test_source_url_http_passes():
    schema = _schema()
    record = _base_record()
    record["metadata"]["factual_confidence"] = "verified"
    record["metadata"]["source_name"] = "Test Source"
    record["metadata"]["source_url"] = "http://example.com/"
    record["metadata"]["source_accessed_at"] = "2026-01-15T10:30:00Z"
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx, enable_provenance=True)
    assert result.valid is True, f"Expected valid for http URL: {result.errors}"


def test_source_url_https_passes():
    schema = _schema()
    record = _base_record()
    record["metadata"]["factual_confidence"] = "verified"
    record["metadata"]["source_name"] = "Test Source"
    record["metadata"]["source_url"] = "https://bbs.gov.bd/"
    record["metadata"]["source_accessed_at"] = "2026-01-15T10:30:00Z"
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx, enable_provenance=True)
    assert result.valid is True, f"Expected valid for https URL: {result.errors}"


def test_validate_provenance_standalone():
    """Test validate_provenance function directly."""
    record_verified = {
        "metadata": {"factual_confidence": "verified", "source_name": "X", "source_url": "https://x.com/", "source_accessed_at": "2026-01-01T00:00:00Z"}
    }
    assert validate_provenance(record_verified) == []

    record_missing = {
        "metadata": {"factual_confidence": "verified", "source_name": "X"}
    }
    errors = validate_provenance(record_missing)
    assert len(errors) > 0
    assert any("source_url" in e and "source_accessed_at" in e for e in errors)

    record_no_confidence = {"metadata": {}}
    assert validate_provenance(record_no_confidence) == []

    record_estimate = {"metadata": {"factual_confidence": "estimate"}}
    assert validate_provenance(record_estimate) == []

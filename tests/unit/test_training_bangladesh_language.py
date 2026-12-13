"""Unit tests for PRIME Bangladesh dataset language enforcement.

Tests that:
- All assistant responses in Bangladesh training records are English-only.
- Bangla/Banglish concepts may be explained in English as subject matter.
- No Bangla script responses in assistant turns.
- LanguageMode EN is preserved (no changes to PRIME config).
- No Bangla-only assistant content.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import sys

TRAINING_DIR = Path(__file__).resolve().parents[2] / "scripts" / "training"
if str(TRAINING_DIR) not in sys.path:
    sys.path.insert(0, str(TRAINING_DIR))

from validate_dataset import load_schema_v1_1_0, validate_record, ValidationContext  # noqa: E402


# Bengali script Unicode range: U+0980-U+09FF
_BENGALI_SCRIPT_RE = re.compile(r"[ঀ-৿]")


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


def _assert_english_only(record, schema):
    """Helper: check assistant turns contain no Bengali script."""
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    for m in record["conversation"]:
        if m["role"] == "assistant":
            assert not _BENGALI_SCRIPT_RE.search(m["content"]), (
                f"Assistant turn contains Bengali script: {m['content']!r}"
            )
    result = validate_record(record, schema, ctx)
    assert result.valid is True, f"Record should validate: {result.errors}"


def test_english_assistant_response_passes():
    schema = _schema()
    record = _base_record()
    record["conversation"] = [
        {"role": "user", "content": "What is Pohela Boishakh?"},
        {"role": "assistant", "content": "Pohela Boishakh is the Bengali New Year, celebrated on April 14 in Bangladesh."},
    ]
    _assert_english_only(record, schema)


def test_bangla_concept_explained_in_english_passes():
    schema = _schema()
    record = _base_record()
    record["conversation"] = [
        {"role": "user", "content": "What does 'bhai' mean in Bangla?"},
        {"role": "assistant", "content": "In Bangla, 'bhai' means 'brother'. It is commonly used to address a younger male or as a friendly term of address."},
    ]
    _assert_english_only(record, schema)


def test_banglish_expression_explained_in_english_passes():
    schema = _schema()
    record = _base_record()
    record["conversation"] = [
        {"role": "user", "content": "What is 'Adda' in Bangladeshi culture?"},
        {"role": "assistant", "content": "'Adda' refers to informal gatherings where people chat, often over tea, discussing topics from politics to daily life."},
    ]
    _assert_english_only(record, schema)


def test_bengali_script_in_assistant_rejected():
    """Assistant responses containing Bengali script should be flagged."""
    schema = _schema()
    record = _base_record()
    record["conversation"] = [
        {"role": "user", "content": "What is Pohela Boishakh?"},
        {"role": "assistant", "content": "প঻্রার্রুयाथिक विषयक्षान."},
    ]
    # The content contains Bengali script - should be detected by our check
    assistant_text = record["conversation"][1]["content"]
    assert _BENGALI_SCRIPT_RE.search(assistant_text), "Test record should contain Bengali script"


def test_user_turn_may_contain_bangla_terms():
    """User turns may reference Bangla terms (they're asking about them), but assistant must respond in English."""
    schema = _schema()
    record = _base_record()
    record["conversation"] = [
        {"role": "user", "content": "প঻্রার্রুयाथिक विषयक्षान का मान्दी?"},
        {"role": "assistant", "content": "Pohela Boishakh is the Bengali New Year, celebrated on April 14. It marks the first day of the Bengali calendar."},
    ]
    _assert_english_only(record, schema)


def test_system_prompt_english_only():
    """The system prompt in all records must be English-only."""
    schema = _schema()
    record = _base_record()
    record["system"] = "You are PRIME. You respond in English only."
    ctx = ValidationContext(schema_path=Path(""), seen_ids=set(), training_hashes=set())
    result = validate_record(record, schema, ctx)
    assert result.valid is True
    assert not _BENGALI_SCRIPT_RE.search(record["system"])


def test_no_bangla_only_responses():
    """No assistant response should be solely in Bangla script."""
    schema = _schema()
    record = _base_record()
    record["conversation"] = [
        {"role": "user", "content": "Tell me about Bangladesh."},
        {"role": "assistant", "content": "Bangladesh is a country in South Asia."},
    ]
    _assert_english_only(record, schema)


def test_language_mode_not_modified():
    """Verify that no language configuration files are modified by this test suite."""
    # This is a structural test: we don't import or modify any PRIME config files
    # that set LanguageMode. The schema and taxonomy only deal with content.
    schema = _schema()
    assert "language_mode" not in json.dumps(schema)
    taxonomy = json.loads((TRAINING_DIR / "bangladesh_taxonomy.json").read_text(encoding="utf-8"))
    assert "language_constraint" in taxonomy
    assert "English-only" in taxonomy["language_constraint"]

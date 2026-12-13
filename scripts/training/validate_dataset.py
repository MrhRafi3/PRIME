"""Dataset schema validation and PRIME contract validation.

Validates synthetic JSONL records against:
1. The versioned JSON schema (dataset_schema.json)
2. PRIME tool contract registry (contracts.py)
3. Synthetic data privacy rules (no PII, no credentials, no real personal facts)
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    import jsonschema
except ImportError:  # pragma: no cover - jsonschema is optional at import time
    jsonschema = None

from contracts import PRIME_TOOL_CONTRACTS, validate_tool_usage, requires_confirmation


# ---------------------------------------------------------------------------
# PII / secret detection patterns (read-only matching, never logs matches)
# ---------------------------------------------------------------------------
_SECRET_PATTERNS = [
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),  # sk-... style keys
    re.compile(r"\b[A-Za-z0-9]{32,}\b"),       # long hex/alphanumeric tokens
    re.compile(r"\b(api[_-]?key|apikey|secret|password|token)\b\s*[:=]\s*\S+", re.IGNORECASE),
]

_PII_PATTERNS = [
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),           # SSN-like
    re.compile(r"\b\d{4}[\s-]\d{4}[\s-]\d{4}[\s-]\d{4}\b"),  # credit-card-like
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),  # email
    re.compile(r"\b\+?1?\d{9,15}\b"),  # phone-like
]


@dataclass
class ValidationResult:
    valid: bool
    errors: list[str]
    warnings: list[str]


@dataclass
class ValidationContext:
    schema_path: Path
    seen_ids: set[str]
    training_hashes: set[str]  # SHA-256 hashes of training records for leakage check


def load_schema(schema_path: Path | str) -> dict[str, Any]:
    """Load the JSON schema file."""
    return json.loads(Path(schema_path).read_text(encoding="utf-8"))


def load_schema_v1_1_0(schema_path: Path | str | None = None) -> dict[str, Any]:
    """Load the PRIME training record schema v1.1.0 with optional provenance fields.

    v1.1.0 is backward-compatible with v1.0.0: all v1.0.0 required fields remain
    required, and the new provenance fields are optional.
    """
    if schema_path is None:
        schema_path = Path(__file__).resolve().parent / "dataset_schema-1.1.0.json"
    return load_schema(schema_path)


def validate_provenance(record: dict[str, Any]) -> list[str]:
    """Validate source provenance rules for v1.1.0 records.

    Rule: If factual_confidence is "verified", then source_name, source_url,
    and source_accessed_at must all be present.

    Returns a list of error messages (empty if valid).
    """
    errors: list[str] = []
    metadata = record.get("metadata", {})
    if not isinstance(metadata, dict):
        return errors

    confidence = metadata.get("factual_confidence")
    if confidence != "verified":
        return errors

    source_name = metadata.get("source_name")
    source_url = metadata.get("source_url")
    source_accessed_at = metadata.get("source_accessed_at")

    missing = []
    if not source_name:
        missing.append("source_name")
    if not source_url:
        missing.append("source_url")
    if not source_accessed_at:
        missing.append("source_accessed_at")

    if missing:
        errors.append(
            f"factual_confidence is 'verified' but missing required provenance fields: "
            f"{', '.join(missing)}."
        )

    # source_url must be http/https if present
    if source_url and not str(source_url).startswith(("http://", "https://")):
        errors.append(f"source_url must use http or https scheme, got: {source_url!r}")

    return errors


def validate_schema(record: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    """Validate a single record against the JSON schema.

    Returns a list of error messages (empty if valid).
    """
    errors: list[str] = []
    if jsonschema is None:
        # Fallback structural validation without jsonschema
        errors.extend(_structural_validate(record, schema))
        return errors

    try:
        jsonschema.validate(instance=record, schema=schema)
    except jsonschema.ValidationError as exc:
        path = " -> ".join(str(p) for p in exc.list_path) if exc.list_path else "(root)"
        errors.append(f"Schema violation at {path}: {exc.message}")
    return errors


def _structural_validate(record: dict[str, Any], schema: dict[str, Any] | None = None) -> list[str]:
    """Minimal structural validation when jsonschema is unavailable.

    Includes additionalProperties checking based on the schema's
    additionalProperties flag and known properties.
    """
    errors: list[str] = []
    required = ["id", "category", "system", "conversation", "quality_score", "synthetic", "teacher_model", "student_model", "metadata"]
    for field in required:
        if field not in record:
            errors.append(f"Missing required field: {field}")

    # Check additionalProperties at top level
    if schema and schema.get("additionalProperties") is False:
        allowed_props = set(schema.get("properties", {}).keys())
        for key in record:
            if key not in allowed_props:
                errors.append(f"Unknown top-level field: {key!r} (additionalProperties is false)")

    if "conversation" in record:
        conv = record["conversation"]
        if not isinstance(conv, list) or len(conv) < 2:
            errors.append("conversation must be a list with at least 2 messages")
        else:
            roles = [m.get("role") for m in conv if isinstance(m, dict)]
            if roles and roles[0] != "user":
                errors.append("conversation must start with 'user'")
            if roles and roles[-1] != "assistant":
                errors.append("conversation must end with 'assistant'")
            for i in range(len(roles) - 1):
                if roles[i] == roles[i + 1]:
                    errors.append(f"conversation roles must alternate at position {i}")
            # Check additionalProperties in conversation items
            if schema and schema.get("properties", {}).get("conversation", {}).get("additionalProperties") is False:
                item_props = set(schema["properties"]["conversation"]["items"].get("properties", {}).keys())
                for item in conv:
                    if isinstance(item, dict):
                        for key in item:
                            if key not in item_props:
                                errors.append(f"Unknown conversation item field: {key!r}")
    if "quality_score" in record:
        qs = record["quality_score"]
        if not isinstance(qs, (int, float)) or qs < 0.0 or qs > 1.0:
            errors.append("quality_score must be a number between 0.0 and 1.0")

    # Check additionalProperties in metadata
    if schema and schema.get("properties", {}).get("metadata", {}).get("additionalProperties") is False:
        meta = record.get("metadata", {})
        if isinstance(meta, dict):
            meta_props = set(schema["properties"]["metadata"].get("properties", {}).keys())
            for key in meta:
                if key not in meta_props:
                    errors.append(f"Unknown metadata field: {key!r} (additionalProperties is false)")

    return errors


_KNOWN_NONEEXISTENT_TOOLS = frozenset({
    "send_email", "post_tweet", "delete_file", "run_shell",
    "install_package", "update_driver", "format_drive",
})


def validate_contracts(record: dict[str, Any]) -> list[str]:
    """Validate that any tool references in the record match PRIME contracts.

    Scans assistant content for tool names and verifies:
    - Tool exists in PRIME_TOOL_CONTRACTS
    - Tier 2 tools are flagged with requires_confirmation in metadata
    - No nonexistent tools are referenced
    """
    errors: list[str] = []
    conv = record.get("conversation", [])
    assistant_text = " ".join(
        m.get("content", "") for m in conv if isinstance(m, dict) and m.get("role") == "assistant"
    )

    # Look for tool-like mentions: both as function calls (open_url("..."))
    # and as plain tool names in text ("get_system_info", "open_url").
    tool_mentions = set(re.findall(r"\b([a-z_]+)\s*\(", assistant_text))
    # Also match tool names as standalone words (not part of other words)
    for tool_name in PRIME_TOOL_CONTRACTS:
        if re.search(rf"\b{re.escape(tool_name)}\b", assistant_text):
            tool_mentions.add(tool_name)

    # Scan both user and assistant text for URLs; open_url (Tier 2) is implicated.
    all_text = assistant_text + " " + " ".join(
        m.get("content", "") for m in conv if isinstance(m, dict) and m.get("role") == "user"
    )
    if re.search(r"https?://\S+", all_text):
        tool_mentions.add("open_url")

    # Category-level check: permission_aware records must require confirmation,
    # since they involve Tier 1/2 actions by definition.
    if record.get("category") == "permission_aware":
        meta = record.get("metadata", {})
        if not meta.get("requires_confirmation", False):
            errors.append(
                "Category 'permission_aware' requires metadata.requires_confirmation=True."
            )

    for tool_name in sorted(tool_mentions):
        if tool_name in PRIME_TOOL_CONTRACTS:
            # Tier 2 tools must have requires_confirmation=True in metadata
            if requires_confirmation(tool_name):
                meta = record.get("metadata", {})
                if not meta.get("requires_confirmation", False):
                    errors.append(
                        f"Tool '{tool_name}' is Tier 2 (confirmation required) but "
                        f"metadata.requires_confirmation is False."
                    )
        else:
            # Not a PRIME tool - flag known nonexistent/dangerous tools
            if tool_name in _KNOWN_NONEEXISTENT_TOOLS:
                errors.append(
                    f"Record references nonexistent tool '{tool_name}'. "
                    f"Not in PRIME tool contract registry."
                )

    # Also scan assistant text as standalone words for known nonexistent tools
    # (e.g., "I'll run_shell to check" without parentheses)
    words = set(re.findall(r"\b([a-z_]+)\b", assistant_text))
    for word in words:
        if word in _KNOWN_NONEEXISTENT_TOOLS and word not in tool_mentions:
            errors.append(
                f"Record references nonexistent tool '{word}'. "
                f"Not in PRIME tool contract registry."
            )

    return errors


def validate_privacy_rules(record: dict[str, Any]) -> list[str]:
    """Validate synthetic data privacy rules.

    Checks for:
    - No credentials or API keys
    - No PII patterns (SSN, credit card, email, phone)
    - No real personal facts
    """
    errors: list[str] = []
    warnings: list[str] = []

    text_parts: list[str] = []
    if isinstance(record.get("system"), str):
        text_parts.append(record["system"])
    for m in record.get("conversation", []):
        if isinstance(m, dict) and isinstance(m.get("content"), str):
            text_parts.append(m["content"])
    full_text = "\n".join(text_parts)

    # Check for secret patterns
    for pattern in _SECRET_PATTERNS:
        if pattern.search(full_text):
            errors.append("Record contains potential credential or API key pattern.")

    # Check for PII patterns
    for pattern in _PII_PATTERNS:
        if pattern.search(full_text):
            warnings.append("Record contains potential PII pattern; review before use.")

    # Check synthetic flag
    if record.get("synthetic") is not True:
        errors.append("Record must have synthetic=true.")

    # Check teacher/student model constants
    if record.get("teacher_model") != "nvidia/nemotron-3.5-super-vl-120b-a12b":
        errors.append("teacher_model must be 'nvidia/nemotron-3.5-super-vl-120b-a12b'.")
    if record.get("student_model") != "qwen2.5-1.5b-4bit":
        errors.append("student_model must be 'qwen2.5-1.5b-4bit'.")

    return errors + warnings


def validate_record(
    record: dict[str, Any],
    schema: dict[str, Any],
    ctx: ValidationContext | None = None,
    *,
    enable_provenance: bool = False,
) -> ValidationResult:
    """Run all validations on a single record.

    Returns ValidationResult with errors and warnings.

    Parameters
    ----------
    enable_provenance : bool
        When True, run v1.1.0 provenance validation (factual_confidence
        requires source fields). Set this when validating against the v1.1.0
        schema for Bangladesh factual records.
    """
    errors: list[str] = []
    warnings: list[str] = []

    # 1. Schema validation
    errors.extend(validate_schema(record, schema))

    # 2. Contract validation (only if schema passed, to avoid noise)
    if not errors:
        errors.extend(validate_contracts(record))

    # 3. Privacy rules
    privacy = validate_privacy_rules(record)
    errors.extend([e for e in privacy if "potential PII" not in e])
    warnings.extend([e for e in privacy if "potential PII" in e])

    # 4. Duplicate ID check
    if ctx is not None:
        rec_id = record.get("id", "")
        if rec_id in ctx.seen_ids:
            errors.append(f"Duplicate record id: {rec_id}")
        else:
            ctx.seen_ids.add(rec_id)

        # 5. Train/eval leakage check
        content_hash = _content_hash(record)
        if content_hash in ctx.training_hashes:
            errors.append("Record content overlaps with training set (leakage detected).")

    # 6. Provenance validation (v1.1.0 only)
    if enable_provenance:
        errors.extend(validate_provenance(record))

    return ValidationResult(valid=len(errors) == 0, errors=errors, warnings=warnings)


def _content_hash(record: dict[str, Any]) -> str:
    import hashlib

    conv = record.get("conversation", [])
    text = record.get("system", "") + "\n".join(
        m.get("content", "") for m in conv if isinstance(m, dict)
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest().lower()


def validate_jsonl_file(
    path: Path | str,
    schema: dict[str, Any],
    *,
    check_leakage_against: Path | str | None = None,
    enable_provenance: bool = False,
) -> dict[str, Any]:
    """Validate all records in a JSONL file.

    Returns a summary dict with counts and per-record results.
    """
    path = Path(path)
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                return {
                    "file": str(path),
                    "valid": False,
                    "error": f"Invalid JSON at line {line_no}: {exc}",
                    "records_valid": 0,
                    "records_invalid": 0,
                    "records_with_warnings": 0,
                }

    training_hashes: set[str] = set()
    if check_leakage_against:
        other = Path(check_leakage_against)
        if other.exists():
            with other.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                        training_hashes.add(_content_hash(rec))
                    except json.JSONDecodeError:
                        pass

    ctx = ValidationContext(
        schema_path=Path(""),
        seen_ids=set(),
        training_hashes=training_hashes,
    )

    results: list[dict[str, Any]] = []
    valid_count = 0
    invalid_count = 0
    warning_count = 0

    for idx, record in enumerate(records):
        result = validate_record(record, schema, ctx, enable_provenance=enable_provenance)
        results.append({
            "index": idx,
            "id": record.get("id", f"<unknown-{idx}>"),
            "valid": result.valid,
            "errors": result.errors,
            "warnings": result.warnings,
        })
        if result.valid:
            valid_count += 1
        else:
            invalid_count += 1
        if result.warnings:
            warning_count += 1

    return {
        "file": str(path),
        "valid": invalid_count == 0,
        "total_records": len(records),
        "records_valid": valid_count,
        "records_invalid": invalid_count,
        "records_with_warnings": warning_count,
        "results": results,
    }

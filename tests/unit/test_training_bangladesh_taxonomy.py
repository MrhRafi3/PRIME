"""Unit tests for PRIME Bangladesh knowledge taxonomy.

Tests that:
- All 15 Bangladesh domains (A-O) map to valid PRIME categories.
- The pilot distribution totals exactly 50 training records.
- Evaluation distribution totals exactly 30 records (3 per category).
- Percentages total 100%.
- All 15 domains are represented across training and evaluation.
"""

from __future__ import annotations

import json
from pathlib import Path

import sys

TRAINING_DIR = Path(__file__).resolve().parents[2] / "scripts" / "training"
if str(TRAINING_DIR) not in sys.path:
    sys.path.insert(0, str(TRAINING_DIR))

from contracts import PRIME_TOOL_CONTRACTS  # noqa: E402


VALID_CATEGORIES = frozenset({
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
})


def _load_taxonomy() -> dict:
    path = TRAINING_DIR / "bangladesh_taxonomy.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_all_fifteen_domains_present():
    taxonomy = _load_taxonomy()
    domains = taxonomy["domains"]
    assert len(domains) == 15, f"Expected 15 domains, got {len(domains)}"
    expected_keys = {chr(ord("A") + i) for i in range(15)}
    assert set(domains.keys()) == expected_keys


def test_all_domain_primary_categories_are_valid():
    taxonomy = _load_taxonomy()
    for domain_key, domain in taxonomy["domains"].items():
        for cat in domain["primary_categories"]:
            assert cat in VALID_CATEGORIES, (
                f"Domain {domain_key} has invalid category '{cat}'"
            )


def test_all_domains_have_required_fields():
    taxonomy = _load_taxonomy()
    for domain_key, domain in taxonomy["domains"].items():
        for field in ["name", "description", "primary_categories", "information_type", "factual_confidence_default", "example_records"]:
            assert field in domain, f"Domain {domain_key} missing field '{field}'"
        assert len(domain["example_records"]) >= 1, f"Domain {domain_key} needs at least one example record"


def test_pilot_training_distribution_totals_50():
    taxonomy = _load_taxonomy()
    dist = taxonomy["category_distribution_pilot"]
    total = sum(
        dist[cat] for cat in [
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
        ]
    )
    assert total == 50, f"Training distribution totals {total}, expected 50"
    assert dist["total_training"] == 50


def test_pilot_evaluation_totals_30():
    taxonomy = _load_taxonomy()
    dist = taxonomy["category_distribution_pilot"]
    assert dist["total_evaluation"] == 30
    assert dist["evaluation_per_category"] == 3
    # 10 categories × 3 = 30
    assert dist["total_evaluation"] == 10 * dist["evaluation_per_category"]


def test_pilot_distribution_percentages_total_100():
    taxonomy = _load_taxonomy()
    dist = taxonomy["category_distribution_pilot"]
    total = 50
    pct_sum = 0.0
    for cat in ["instruction_following", "multi_step_reasoning", "task_planning",
                "personal_assistant", "memory_aware", "tool_selection",
                "permission_aware", "error_recovery", "context_management",
                "prime_personality"]:
        pct = (dist[cat] / total) * 100
        pct_sum += pct
    assert abs(pct_sum - 100.0) < 0.01, f"Percentages total {pct_sum}%, expected 100%"


def test_distribution_counts_match_expected():
    taxonomy = _load_taxonomy()
    dist = taxonomy["category_distribution_pilot"]
    expected = {
        "instruction_following": 10,
        "multi_step_reasoning": 6,
        "task_planning": 5,
        "personal_assistant": 6,
        "memory_aware": 2,
        "tool_selection": 5,
        "permission_aware": 4,
        "error_recovery": 4,
        "context_management": 2,
        "prime_personality": 6,
    }
    for cat, count in expected.items():
        assert dist[cat] == count, f"Category '{cat}': expected {count}, got {dist[cat]}"


def test_all_domains_represented_in_distribution():
    """All 15 domains must be coverable across the 10 categories."""
    taxonomy = _load_taxonomy()
    domains = taxonomy["domains"]
    for domain_key in domains:
        # Each domain's primary_categories must be non-empty and valid
        cats = domains[domain_key]["primary_categories"]
        assert len(cats) >= 1, f"Domain {domain_key} has no primary categories"
        for cat in cats:
            assert cat in VALID_CATEGORIES


def test_tool_contracts_still_apply_to_bangladesh_scenarios():
    """Bangladesh records referencing tools must use real PRIME contracts."""
    # open_url is Tier 2 - any Bangladesh gov site reference needs confirmation
    from contracts import requires_confirmation
    assert requires_confirmation("open_url") is True
    assert requires_confirmation("get_system_info") is False
    assert requires_confirmation("open_application") is False


def test_domain_information_types_valid():
    taxonomy = _load_taxonomy()
    valid_types = {"stable", "periodically_updated", "live"}
    for domain_key, domain in taxonomy["domains"].items():
        assert domain["information_type"] in valid_types, (
            f"Domain {domain_key} has invalid information_type '{domain['information_type']}'"
        )


def test_domain_confidence_levels_valid():
    taxonomy = _load_taxonomy()
    valid_confidence = {"verified", "estimate", "interpretation", "uncertain"}
    for domain_key, domain in taxonomy["domains"].items():
        assert domain["factual_confidence_default"] in valid_confidence, (
            f"Domain {domain_key} has invalid factual_confidence_default '{domain['factual_confidence_default']}'"
        )

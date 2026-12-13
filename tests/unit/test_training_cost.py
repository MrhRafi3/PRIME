"""Unit tests for PRIME training cost tracker and spending-limit enforcement.

Tests that CostTracker correctly:
- Tracks input/output token usage and estimated cost
- Enforces pilot cap ($1) and total budget ($4)
- Raises BudgetExceededError before exceeding cap
- Reports remaining budget and call count
- Supports dry-run estimation
"""

import sys
from pathlib import Path

TRAINING_DIR = Path(__file__).resolve().parents[2] / "scripts" / "training"
if str(TRAINING_DIR) not in sys.path:
    sys.path.insert(0, str(TRAINING_DIR))

from cost_tracker import CostTracker, BudgetExceededError  # noqa: E402
from pathlib import Path


def test_initial_state():
    tracker = CostTracker(mode="pilot")
    assert tracker.estimated_cost_usd == 0.0
    assert tracker.effective_cap_usd == 1.00
    assert tracker.remaining_usd == 1.00
    assert tracker.call_count == 0
    assert tracker.is_pilot is True


def test_record_call_under_cap():
    tracker = CostTracker(mode="pilot")
    usage = tracker.record_call(input_tokens=100_000, output_tokens=50_000)
    # input: 100k * $0.60/1M = $0.06, output: 50k * $1.20/1M = $0.06, total = $0.12
    assert usage.input_tokens == 100_000
    assert usage.output_tokens == 50_000
    assert tracker.estimated_cost_usd == 0.12
    assert tracker.call_count == 1


def test_budget_exceeded_before_cap():
    """A call that would push cost over the cap is rejected BEFORE recording."""
    tracker = CostTracker(mode="pilot")
    # Pilot cap is $1.00. Try to record a call that costs $2.00.
    # input: 2M tokens * $0.60/1M = $1.20 (already over)
    try:
        tracker.record_call(input_tokens=2_000_000, output_tokens=0)
        assert False, "Expected BudgetExceededError"
    except BudgetExceededError:
        pass
    # State unchanged
    assert tracker.call_count == 0
    assert tracker.estimated_cost_usd == 0.0


def test_total_budget_mode():
    tracker = CostTracker(mode="full")
    assert tracker.effective_cap_usd == 4.00
    assert tracker.remaining_usd == 4.00


def test_can_afford():
    tracker = CostTracker(mode="pilot")
    # Small call should be affordable
    assert tracker.can_afford(additional_input_tokens=10_000, additional_output_tokens=5_000) is True
    # Huge call should not
    assert tracker.can_afford(additional_input_tokens=100_000_000, additional_output_tokens=0) is False


def test_remaining_usd_decreases():
    tracker = CostTracker(mode="pilot")
    initial = tracker.remaining_usd
    tracker.record_call(input_tokens=100_000, output_tokens=50_000)
    assert tracker.remaining_usd < initial


def test_within_budget_after_small_calls():
    tracker = CostTracker(mode="pilot")
    tracker.record_call(input_tokens=100_000, output_tokens=50_000)  # $0.12
    tracker.record_call(input_tokens=100_000, output_tokens=50_000)  # $0.12
    summary = tracker.summary()
    assert summary["within_budget"] is True
    assert tracker.estimated_cost_usd == 0.24


def test_summary_contains_all_fields():
    tracker = CostTracker(mode="pilot")
    tracker.record_call(input_tokens=50_000, output_tokens=25_000)
    summary = tracker.summary()
    required_keys = [
        "mode", "effective_cap_usd", "total_budget_usd", "pilot_cap_usd",
        "input_tokens", "output_tokens", "total_tokens", "estimated_cost_usd",
        "remaining_usd", "call_count", "within_budget", "history",
    ]
    for key in required_keys:
        assert key in summary, f"Missing key: {key}"
    assert summary["input_tokens"] == 50_000
    assert summary["output_tokens"] == 25_000
    assert summary["call_count"] == 1

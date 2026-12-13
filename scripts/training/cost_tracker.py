"""Nemotron API cost tracking and hard spending-limit enforcement.

Pricing basis (LiteLLM provider mapping for NVIDIA Nemotron 3.5 Super VL 120B):
  Input:  $0.60 per 1M tokens
  Output: $1.20 per 1M tokens

These are provider rates as mapped in LiteLLM's pricing configuration. Actual
costs may vary by endpoint. All figures are estimates; the tracker enforces
hard caps based on observed token usage.

All values in USD. No API keys are stored or logged here.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


# Per-1M-token pricing (USD)
INPUT_PRICE_PER_1M = 0.60
OUTPUT_PRICE_PER_1M = 1.20

# Default hard caps (USD)
DEFAULT_TOTAL_BUDGET = 4.00
DEFAULT_PILOT_CAP = 1.00


@dataclass
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    def estimated_cost_usd(self) -> float:
        input_cost = (self.input_tokens / 1_000_000) * INPUT_PRICE_PER_1M
        output_cost = (self.output_tokens / 1_000_000) * OUTPUT_PRICE_PER_1M
        return round(input_cost + output_cost, 6)


@dataclass
class CostTracker:
    """Thread-safe cost tracker with hard spending limits.

    Usage is recorded per API call. The tracker raises BudgetExceededError
    before any call that would push estimated cost over the configured cap.
    """

    total_budget_usd: float = DEFAULT_TOTAL_BUDGET
    pilot_cap_usd: float = DEFAULT_PILOT_CAP
    mode: str = "pilot"  # "pilot" or "full"

    _usage: TokenUsage = field(default_factory=TokenUsage)
    _call_count: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _history: list[dict[str, Any]] = field(default_factory=list)

    @property
    def estimated_cost_usd(self) -> float:
        return self._usage.estimated_cost_usd()

    @property
    def effective_cap_usd(self) -> float:
        return self.pilot_cap_usd if self.mode == "pilot" else self.total_budget_usd

    @property
    def remaining_usd(self) -> float:
        return max(0.0, self.effective_cap_usd - self.estimated_cost_usd)

    @property
    def call_count(self) -> int:
        return self._call_count

    @property
    def is_pilot(self) -> bool:
        return self.mode == "pilot"

    def can_afford(self, additional_input_tokens: int, additional_output_tokens: int) -> bool:
        """Return True if a call with the given token counts would stay under cap."""
        projected = TokenUsage(
            input_tokens=self._usage.input_tokens + additional_input_tokens,
            output_tokens=self._usage.output_tokens + additional_output_tokens,
        )
        return projected.estimated_cost_usd() <= self.effective_cap_usd

    def record_call(
        self,
        input_tokens: int,
        output_tokens: int,
        *,
        model: str = "nvidia/nemotron-3.5-super-vl-120b-a12b",
        call_type: str = "generation",
    ) -> TokenUsage:
        """Record a completed API call and return cumulative usage.

        Raises BudgetExceededError if recording would exceed the effective cap.
        """
        with self._lock:
            projected = TokenUsage(
                input_tokens=self._usage.input_tokens + input_tokens,
                output_tokens=self._usage.output_tokens + output_tokens,
            )
            cost = projected.estimated_cost_usd()
            if cost > self.effective_cap_usd + 1e-9:
                raise BudgetExceededError(
                    f"Call would exceed {self.mode} cap of "
                    f"${self.effective_cap_usd:.2f} USD. "
                    f"Projected cost: ${cost:.4f} USD "
                    f"(input={self._usage.input_tokens + input_tokens:,}, "
                    f"output={self._usage.output_tokens + output_tokens:,})."
                )

            self._usage = projected
            self._call_count += 1
            entry = {
                "call_index": self._call_count,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "call_cost_usd": round(
                    (input_tokens / 1_000_000) * INPUT_PRICE_PER_1M
                    + (output_tokens / 1_000_000) * OUTPUT_PRICE_PER_1M,
                    6,
                ),
                "cumulative_cost_usd": cost,
                "model": model,
                "call_type": call_type,
            }
            self._history.append(entry)
            return self._usage

    def summary(self) -> dict[str, Any]:
        with self._lock:
            return {
                "mode": self.mode,
                "effective_cap_usd": self.effective_cap_usd,
                "total_budget_usd": self.total_budget_usd,
                "pilot_cap_usd": self.pilot_cap_usd,
                "input_tokens": self._usage.input_tokens,
                "output_tokens": self._usage.output_tokens,
                "total_tokens": self._usage.total_tokens,
                "estimated_cost_usd": self.estimated_cost_usd,
                "remaining_usd": self.remaining_usd,
                "call_count": self._call_count,
                "within_budget": self.estimated_cost_usd <= self.total_budget_usd,
                "history": list(self._history),
            }

    def save_summary(self, path: Path | str) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.summary(), indent=2), encoding="utf-8")


class BudgetExceededError(RuntimeError):
    """Raised when an API call would exceed the configured spending cap."""

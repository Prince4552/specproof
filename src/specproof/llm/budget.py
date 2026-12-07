"""Per-run budget guard. Projected cost is checked before every live call."""

from __future__ import annotations

from dataclasses import dataclass

from specproof.errors import BudgetExceededError


@dataclass
class BudgetGuard:
    max_usd: float

    def check(self, spent_usd: float, projected_call_usd: float) -> None:
        """Raise `BudgetExceededError` if this call could push the run over the cap."""
        if projected_call_usd <= 0 and spent_usd <= self.max_usd:
            return  # free local calls never hit the cap
        if spent_usd + projected_call_usd > self.max_usd:
            raise BudgetExceededError(
                f"run budget ${self.max_usd:.2f} would be exceeded "
                f"(spent ${spent_usd:.4f}, next call up to ${projected_call_usd:.4f}); "
                "raise SPECPROOF_MAX_USD_PER_RUN or use the free local model"
            )


from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class ToxicityConfig:
    book_weight: float = 0.25
    trade_weight: float = 0.35
    volatility_weight: float = 0.25
    consecutive_fill_weight: float = 0.15

    volatility_reference: float = 0.01

    toxic_threshold: float = 0.60
    recovery_threshold: float = 0.35

    recovery_observations: int = 3
    max_consecutive_fills: int = 5


@dataclass(frozen=True)
class ToxicityResult:
    score: float
    is_toxic: bool
    should_recover: bool
    reasons: tuple[str, ...]


class ToxicityDetector:
    """Transparent heuristic detector for potentially toxic order flow."""

    def __init__(self, config: ToxicityConfig | None = None) -> None:
        self.config = config or ToxicityConfig()
        self._validate_config()

        self._consecutive_fills = 0
        self._fills_since_observation = 0
        self._safe_observations = 0
        self._toxic_state = False

    def _validate_config(self) -> None:
        c = self.config

        weights = (
            c.book_weight,
            c.trade_weight,
            c.volatility_weight,
            c.consecutive_fill_weight,
        )

        if any(not math.isfinite(w) or w < 0 for w in weights):
            raise ValueError(
                "Toxicity weights must be finite and non-negative."
            )

        if not math.isclose(sum(weights), 1.0, abs_tol=1e-9):
            raise ValueError("Toxicity weights must sum to 1.")

        if (
            not math.isfinite(c.volatility_reference)
            or c.volatility_reference <= 0
        ):
            raise ValueError(
                "Volatility reference must be positive and finite."
            )

        if not (
            math.isfinite(c.toxic_threshold)
            and math.isfinite(c.recovery_threshold)
            and 0 <= c.recovery_threshold < c.toxic_threshold <= 1
        ):
            raise ValueError(
                "Invalid toxicity/recovery thresholds."
            )

        if (
            isinstance(c.recovery_observations, bool)
            or not isinstance(c.recovery_observations, int)
            or c.recovery_observations <= 0
            or isinstance(c.max_consecutive_fills, bool)
            or not isinstance(c.max_consecutive_fills, int)
            or c.max_consecutive_fills <= 0
        ):
            raise ValueError(
                "Recovery and fill counts must be positive integers."
            )

    def record_fill(self, count: int = 1) -> None:
        """Record fills since the previous observation."""

        if (
            isinstance(count, bool)
            or not isinstance(count, int)
            or count < 0
        ):
            raise ValueError(
                "Fill count must be a non-negative integer."
            )

        self._fills_since_observation += count

    def observe(
        self,
        book_imbalance: float,
        trade_imbalance: float,
        volatility: float,
    ) -> ToxicityResult:
        """Calculate toxicity and update the detector's recovery state."""

        values = (
            book_imbalance,
            trade_imbalance,
            volatility,
        )

        if any(not math.isfinite(value) for value in values):
            raise ValueError("Toxicity inputs must be finite.")

        if not -1 <= book_imbalance <= 1:
            raise ValueError(
                "Book imbalance must be between -1 and 1."
            )

        if not -1 <= trade_imbalance <= 1:
            raise ValueError(
                "Trade imbalance must be between -1 and 1."
            )

        if volatility < 0:
            raise ValueError("Volatility cannot be negative.")

        c = self.config

        # A fill streak only continues across consecutive active intervals.
        if self._fills_since_observation > 0:
            self._consecutive_fills += self._fills_since_observation
        else:
            self._consecutive_fills = 0

        self._fills_since_observation = 0

        book_signal = abs(book_imbalance)
        trade_signal = abs(trade_imbalance)

        volatility_signal = min(
            volatility / c.volatility_reference,
            1.0,
        )

        fill_signal = min(
            self._consecutive_fills / c.max_consecutive_fills,
            1.0,
        )

        score = (
            c.book_weight * book_signal
            + c.trade_weight * trade_signal
            + c.volatility_weight * volatility_signal
            + c.consecutive_fill_weight * fill_signal
        )

        score = max(0.0, min(1.0, score))

        reasons = []

        if book_signal >= 0.7:
            reasons.append("strong_book_imbalance")

        if trade_signal >= 0.7:
            reasons.append("strong_trade_imbalance")

        if volatility_signal >= 0.8:
            reasons.append("volatility_spike")

        if fill_signal >= 0.8:
            reasons.append("consecutive_fills")

        if score >= c.toxic_threshold:
            self._toxic_state = True
            self._safe_observations = 0

        elif score <= c.recovery_threshold:
            if self._toxic_state:
                self._safe_observations += 1

        else:
            self._safe_observations = 0

        should_recover = (
            self._toxic_state
            and self._safe_observations >= c.recovery_observations
        )

        if should_recover:
            self._toxic_state = False
            self._safe_observations = 0
            self._consecutive_fills = 0
            self._fills_since_observation = 0

        return ToxicityResult(
            score=score,
            is_toxic=self._toxic_state,
            should_recover=should_recover,
            reasons=tuple(reasons),
        )

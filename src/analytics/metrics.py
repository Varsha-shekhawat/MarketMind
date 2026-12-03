
from __future__ import annotations

import math
from statistics import mean, stdev


def calculate_returns(equity_curve: list[float]) -> list[float]:
    """Calculate period-to-period percentage returns."""

    if any(not math.isfinite(value) for value in equity_curve):
        raise ValueError("Equity values must be finite.")

    if any(value <= 0 for value in equity_curve):
        raise ValueError("Equity values must be positive.")

    return [
        (equity_curve[i] - equity_curve[i - 1]) / equity_curve[i - 1]
        for i in range(1, len(equity_curve))
    ]


def calculate_max_drawdown(equity_curve: list[float]) -> float:
    """Return maximum peak-to-trough drawdown as a fraction."""

    if not equity_curve:
        return 0.0

    if any(not math.isfinite(value) or value <= 0 for value in equity_curve):
        raise ValueError("Equity values must be positive and finite.")

    peak = equity_curve[0]
    max_drawdown = 0.0

    for value in equity_curve:
        peak = max(peak, value)
        drawdown = (peak - value) / peak
        max_drawdown = max(max_drawdown, drawdown)

    return max_drawdown


def calculate_sharpe_ratio(
    equity_curve: list[float],
    periods_per_year: int | None = None,
) -> float:
    """Calculate Sharpe ratio from periodic returns.

    Annualization is applied only when periods_per_year is supplied.
    A zero-volatility series returns 0 rather than infinity.
    """

    returns = calculate_returns(equity_curve)

    if len(returns) < 2:
        return 0.0

    volatility = stdev(returns)
    if volatility == 0:
        return 0.0

    ratio = mean(returns) / volatility

    if periods_per_year is not None:
        if periods_per_year <= 0:
            raise ValueError("Periods per year must be positive.")
        ratio *= math.sqrt(periods_per_year)

    return ratio


def calculate_fill_rate(
    submitted_quantity: int,
    executed_quantity: int,
) -> float:
    """Calculate executed quantity divided by submitted quantity."""

    if submitted_quantity < 0 or executed_quantity < 0:
        raise ValueError("Quantities cannot be negative.")

    if executed_quantity > submitted_quantity:
        raise ValueError("Executed quantity cannot exceed submitted quantity.")

    if submitted_quantity == 0:
        return 0.0

    return executed_quantity / submitted_quantity


def calculate_average_spread(spreads: list[float]) -> float:
    """Calculate average observed spread."""

    if not spreads:
        return 0.0

    if any(not math.isfinite(value) or value < 0 for value in spreads):
        raise ValueError("Spreads must be finite and non-negative.")

    return mean(spreads)


def summarize_performance(
    equity_curve: list[float],
    submitted_quantity: int = 0,
    executed_quantity: int = 0,
    spreads: list[float] | None = None,
) -> dict[str, float]:
    """Return a compact set of comparable performance metrics."""

    if not equity_curve:
        raise ValueError("Equity curve cannot be empty.")

    returns = calculate_returns(equity_curve)

    return {
        "initial_equity": float(equity_curve[0]),
        "final_equity": float(equity_curve[-1]),
        "total_return": (
            equity_curve[-1] - equity_curve[0]
        ) / equity_curve[0],
        "max_drawdown": calculate_max_drawdown(equity_curve),
        "sharpe_ratio": calculate_sharpe_ratio(equity_curve),
        "fill_rate": calculate_fill_rate(
            submitted_quantity, executed_quantity
        ),
        "average_spread": calculate_average_spread(spreads or []),
        "observations": float(len(equity_curve)),
        "return_periods": float(len(returns)),
    }


import pytest

from src.analytics.metrics import (
    calculate_returns,
    calculate_max_drawdown,
    calculate_sharpe_ratio,
    calculate_fill_rate,
    calculate_average_spread,
    summarize_performance,
)


def test_calculates_returns():
    returns = calculate_returns([100, 110, 121])

    assert returns == pytest.approx([0.1, 0.1])


def test_calculates_max_drawdown():
    drawdown = calculate_max_drawdown([100, 120, 90, 110])

    assert drawdown == pytest.approx(0.25)


def test_calculates_sharpe_ratio():
    result = calculate_sharpe_ratio([100, 105, 103, 110])

    assert isinstance(result, float)


def test_zero_volatility_sharpe_returns_zero():
    assert calculate_sharpe_ratio([100, 100, 100]) == 0


def test_calculates_fill_rate():
    assert calculate_fill_rate(100, 75) == 0.75


def test_zero_submitted_quantity_has_zero_fill_rate():
    assert calculate_fill_rate(0, 0) == 0


def test_executed_quantity_cannot_exceed_submitted():
    with pytest.raises(ValueError):
        calculate_fill_rate(10, 11)


def test_calculates_average_spread():
    assert calculate_average_spread([2, 4, 6]) == 4


def test_summarizes_performance():
    result = summarize_performance(
        equity_curve=[100, 105, 103, 110],
        submitted_quantity=100,
        executed_quantity=80,
        spreads=[2, 4],
    )

    assert result["initial_equity"] == 100
    assert result["final_equity"] == 110
    assert result["fill_rate"] == 0.8
    assert result["average_spread"] == 3
    assert result["total_return"] == pytest.approx(0.1)


def test_empty_equity_curve_is_rejected():
    with pytest.raises(ValueError):
        summarize_performance([])


import pytest

from src.experiments.benchmark import (
    SCENARIOS,
    run_single_benchmark,
)


def test_benchmark_returns_required_metrics():
    result = run_single_benchmark(
        strategy_name="adaptive",
        scenario=SCENARIOS[0],
        seed=17,
        steps=10,
    )

    required_fields = {
        "strategy",
        "scenario",
        "seed",
        "net_pnl",
        "max_drawdown",
        "sharpe_ratio",
        "fill_rate",
        "final_inventory",
        "risk_rejections",
        "risk_halted",
    }

    assert required_fields.issubset(result.keys())
    assert result["strategy"] == "adaptive"
    assert result["scenario"] == "normal"
    assert result["steps_completed"] == 10
    assert -1 <= result["max_drawdown"] <= 1
    assert result["fill_rate"] >= 0


def test_benchmark_is_reproducible_for_same_seed():
    first = run_single_benchmark(
        strategy_name="fixed_spread",
        scenario=SCENARIOS[0],
        seed=29,
        steps=12,
    )
    second = run_single_benchmark(
        strategy_name="fixed_spread",
        scenario=SCENARIOS[0],
        seed=29,
        steps=12,
    )

    assert first == second


def test_benchmark_rejects_non_positive_steps():
    with pytest.raises(ValueError):
        run_single_benchmark(
            strategy_name="adaptive",
            scenario=SCENARIOS[0],
            seed=1,
            steps=0,
        )


def test_all_six_scenarios_are_defined():
    names = {scenario.name for scenario in SCENARIOS}

    assert names == {
        "normal",
        "high_volatility",
        "price_jumps",
        "low_liquidity",
        "informed_flow",
        "one_sided_buy_pressure",
    }


import json

import pytest

from src.experiments.reporting import (
    aggregate_results,
    write_aggregate_reports,
)


def sample_results():
    results = []

    values = {
        "fixed_spread": [-100.0, -120.0],
        "inventory_aware": [-80.0, -90.0],
        "adaptive": [-70.0, -110.0],
    }

    for strategy, pnl_values in values.items():
        for seed, pnl in enumerate(pnl_values, start=1):
            results.append({
                "scenario": "normal",
                "strategy": strategy,
                "seed": seed,
                "net_pnl": pnl,
                "max_drawdown": 0.05,
                "fill_rate": 0.4,
                "sharpe_ratio": -0.2,
                "average_inventory_exposure": 1000.0,
                "average_quoted_spread": 6.0,
                "toxic_observations": 2,
                "risk_rejections": 1,
            })

    return results


def test_aggregates_results_across_seeds():
    aggregated = aggregate_results(sample_results())

    assert len(aggregated) == 3

    adaptive = next(
        row for row in aggregated
        if row["strategy"] == "adaptive"
    )

    assert adaptive["mean_net_pnl"] == -90.0
    assert adaptive["median_net_pnl"] == -90.0
    assert adaptive["run_count"] == 2


def test_aggregate_calculates_standard_deviation():
    aggregated = aggregate_results(sample_results())

    fixed = next(
        row for row in aggregated
        if row["strategy"] == "fixed_spread"
    )

    assert fixed["std_net_pnl"] > 0


def test_empty_results_are_rejected():
    with pytest.raises(ValueError):
        aggregate_results([])


def test_missing_metric_is_rejected():
    with pytest.raises(ValueError):
        aggregate_results([{
            "scenario": "normal",
            "strategy": "adaptive",
        }])


def test_reports_are_written(tmp_path):
    write_aggregate_reports(sample_results(), tmp_path)

    assert (tmp_path / "aggregate_results.csv").exists()
    assert (tmp_path / "aggregate_results.json").exists()
    assert (tmp_path / "benchmark_report.md").exists()

    data = json.loads(
        (tmp_path / "aggregate_results.json").read_text(
            encoding="utf-8"
        )
    )

    assert data["run_count"] == 6
    assert len(data["aggregated_results"]) == 3
    assert len(data["scenario_winners"]) == 1
    assert len(data["adaptive_comparisons"]) == 1

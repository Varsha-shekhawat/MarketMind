from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean, median, stdev
from typing import Any


METRICS = (
    "net_pnl",
    "max_drawdown",
    "quote_volume_execution_ratio",
    "sharpe_ratio",
    "average_inventory_exposure",
    "average_quoted_spread",
    "toxic_observations",
    "risk_rejections",
)


def aggregate_results(
    results: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Aggregate strategy performance across seeds for each scenario."""

    if not results:
        raise ValueError("Benchmark results cannot be empty.")

    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)

    for result in results:
        if "scenario" not in result or "strategy" not in result:
            raise ValueError(
                "Each result must contain scenario and strategy."
            )

        normalized = dict(result)

        # Support older benchmark files that used fill_rate.
        if (
            "quote_volume_execution_ratio" not in normalized
            and "fill_rate" in normalized
        ):
            normalized["quote_volume_execution_ratio"] = (
                normalized["fill_rate"]
            )

        for metric in METRICS:
            if metric not in normalized:
                raise ValueError(f"Missing benchmark metric: {metric}")

        grouped[
            (normalized["scenario"], normalized["strategy"])
        ].append(normalized)

    aggregated: list[dict[str, Any]] = []

    for (scenario, strategy), rows in sorted(grouped.items()):
        summary: dict[str, Any] = {
            "scenario": scenario,
            "strategy": strategy,
            "run_count": len(rows),
        }

        for metric in METRICS:
            values = [float(row[metric]) for row in rows]

            summary[f"mean_{metric}"] = round(mean(values), 8)
            summary[f"median_{metric}"] = round(median(values), 8)
            summary[f"std_{metric}"] = round(
                stdev(values) if len(values) > 1 else 0.0,
                8,
            )

        # Backward-compatible aliases for existing consumers.
        for statistic in ("mean", "median", "std"):
            summary[f"{statistic}_fill_rate"] = summary[
                f"{statistic}_quote_volume_execution_ratio"
            ]

        aggregated.append(summary)

    return aggregated


def _scenario_winners(
    aggregated: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Select the highest mean-P&L strategy in each scenario."""

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for row in aggregated:
        grouped[row["scenario"]].append(row)

    winners: list[dict[str, Any]] = []

    for scenario, rows in sorted(grouped.items()):
        winner = max(
            rows,
            key=lambda row: row["mean_net_pnl"],
        )

        ratio = winner["mean_quote_volume_execution_ratio"]

        winners.append(
            {
                "scenario": scenario,
                "best_relative_strategy": winner["strategy"],
                "mean_net_pnl": winner["mean_net_pnl"],
                "mean_max_drawdown": winner["mean_max_drawdown"],
                "mean_quote_volume_execution_ratio": ratio,
                "mean_fill_rate": ratio,
            }
        )

    return winners


def _adaptive_comparisons(
    aggregated: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Compare adaptive mean P&L against both benchmark baselines."""

    lookup = {
        (row["scenario"], row["strategy"]): row
        for row in aggregated
    }

    comparisons: list[dict[str, Any]] = []
    scenarios = sorted(
        {row["scenario"] for row in aggregated}
    )

    for scenario in scenarios:
        adaptive = lookup.get((scenario, "adaptive"))

        if adaptive is None:
            continue

        comparison: dict[str, Any] = {
            "scenario": scenario,
            "adaptive_mean_pnl": adaptive["mean_net_pnl"],
        }

        for baseline in ("fixed_spread", "inventory_aware"):
            baseline_row = lookup.get((scenario, baseline))

            if baseline_row is None:
                continue

            comparison[f"{baseline}_mean_pnl"] = (
                baseline_row["mean_net_pnl"]
            )

            comparison[f"adaptive_vs_{baseline}"] = round(
                adaptive["mean_net_pnl"]
                - baseline_row["mean_net_pnl"],
                8,
            )

        comparisons.append(comparison)

    return comparisons


def write_aggregate_reports(
    results: list[dict[str, Any]],
    output_dir: str | Path,
) -> list[dict[str, Any]]:
    """Write aggregate CSV, JSON, and Markdown reports."""

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)

    aggregated = aggregate_results(results)
    winners = _scenario_winners(aggregated)
    comparisons = _adaptive_comparisons(aggregated)

    # Write aggregate CSV.
    csv_path = destination / "aggregate_results.csv"

    with csv_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(aggregated[0].keys()),
        )
        writer.writeheader()
        writer.writerows(aggregated)

    # Write aggregate JSON.
    json_path = destination / "aggregate_results.json"

    json_path.write_text(
        json.dumps(
            {
                "run_count": len(results),
                "scenario_count": len(
                    {row["scenario"] for row in results}
                ),
                "strategy_count": len(
                    {row["strategy"] for row in results}
                ),
                "aggregated_results": aggregated,
                "scenario_winners": winners,
                "adaptive_comparisons": comparisons,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # Build the Markdown report.
    report_path = destination / "benchmark_report.md"

    lines = [
        "# MarketMind Benchmark Analysis",
        "",
        "## Methodology",
        "",
        f"- Total benchmark runs: {len(results)}",
        f"- Scenarios: {len({row['scenario'] for row in results})}",
        f"- Strategies: {len({row['strategy'] for row in results})}",
        "- Results are aggregated across the supplied random seeds.",
        "- P&L values are simulated outcomes, not guaranteed returns.",
        "- Runs stop when the risk manager halts trading; no artificial "
        "post-halt equity observations are added.",
        "- Sharpe ratio and drawdown use actual recorded equity observations.",
        "- The best strategy is the highest mean-P&L strategy within each "
        "tested scenario.",
        "",
        "## Aggregate Performance",
        "",
        "| Scenario | Strategy | Mean P&L | Median P&L | P&L Std Dev | "
        "Mean Drawdown | Quote-Volume Execution Ratio |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]

    for row in aggregated:
        lines.append(
            f"| {row['scenario']} | {row['strategy']} "
            f"| {row['mean_net_pnl']:.2f} "
            f"| {row['median_net_pnl']:.2f} "
            f"| {row['std_net_pnl']:.2f} "
            f"| {row['mean_max_drawdown']:.4f} "
            f"| {row['mean_quote_volume_execution_ratio']:.4f} |"
        )

    lines.extend(
        [
            "",
            "## Best Relative Strategy by Scenario",
            "",
            "| Scenario | Strategy | Mean P&L | Mean Drawdown | "
            "Quote-Volume Execution Ratio |",
            "|---|---|---:|---:|---:|",
        ]
    )

    for row in winners:
        lines.append(
            f"| {row['scenario']} | {row['best_relative_strategy']} "
            f"| {row['mean_net_pnl']:.2f} "
            f"| {row['mean_max_drawdown']:.4f} "
            f"| {row['mean_quote_volume_execution_ratio']:.4f} |"
        )

    lines.extend(
        [
            "",
            "## Adaptive Strategy vs Baselines",
            "",
            "Positive differences mean adaptive achieved higher mean P&L. "
            "Negative differences mean it underperformed.",
            "",
            "| Scenario | Adaptive P&L | vs Fixed Spread | "
            "vs Inventory Aware |",
            "|---|---:|---:|---:|",
        ]
    )

    for row in comparisons:
        fixed = row.get("adaptive_vs_fixed_spread")
        inventory = row.get("adaptive_vs_inventory_aware")

        fixed_text = (
            f"{fixed:.2f}" if fixed is not None else "N/A"
        )
        inventory_text = (
            f"{inventory:.2f}" if inventory is not None else "N/A"
        )

        lines.append(
            f"| {row['scenario']} "
            f"| {row['adaptive_mean_pnl']:.2f} "
            f"| {fixed_text} "
            f"| {inventory_text} |"
        )

    lines.extend(
        [
            "",
            "## Interpretation Notes",
            "",
            "- A relative winner is not necessarily profitable.",
            "- Negative mean P&L indicates a loss under the tested simulation.",
            "- P&L standard deviation measures variation across seeds.",
            "- Drawdown measures peak-to-trough decline over actual recorded "
            "equity observations.",
            "- Quote-volume execution ratio is executed quantity divided by "
            "the cumulative approved bid-and-ask quote quantity submitted "
            "at each quote refresh. Replaced quote quantities remain in the "
            "denominator; this is not a conventional per-order fill rate.",
            "- Average inventory exposure is the mean absolute inventory "
            "marked at the reference price over actual trading observations.",
            "- These results apply only to the configured simulator, "
            "scenarios, seeds, and run lengths.",
            "- More seeds and out-of-sample scenarios are required before "
            "making broad generalization claims.",
            "",
        ]
    )

    report_path.write_text(
        "\n".join(lines),
        encoding="utf-8",
    )

    return aggregated
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.agents.competing_agents import (
    InformedTrader,
    LiquidityTaker,
    MomentumTrader,
    RandomTrader,
)
from src.execution.execution_engine import ExecutionEngine
from src.experiments.reporting import write_aggregate_reports
from src.market.market_data import MarketDataProcessor
from src.market.simulator import ExchangeConfig, SimulatedExchange
from src.risk.risk_manager import RiskConfig, RiskManager
from src.risk.toxicity import ToxicityDetector
from src.strategy.baseline import (
    FixedSpreadMarketMaker,
    InventoryAwareMarketMaker,
)
from src.strategy.market_maker import AdaptiveMarketMaker


@dataclass(frozen=True)
class Scenario:
    name: str
    volatility: float
    liquidity_levels: int
    base_quantity: int
    jump_probability: float
    jump_scale: float
    agent_type: str


SCENARIOS = (
    Scenario("normal", 0.001, 5, 20, 0.01, 0.01, "mixed"),
    Scenario("high_volatility", 0.018, 5, 20, 0.01, 0.015, "momentum"),
    Scenario("price_jumps", 0.004, 5, 20, 0.08, 0.025, "liquidity"),
    Scenario("low_liquidity", 0.003, 2, 5, 0.01, 0.01, "liquidity"),
    Scenario("informed_flow", 0.003, 5, 20, 0.01, 0.01, "informed"),
    Scenario(
        "one_sided_buy_pressure",
        0.003,
        5,
        20,
        0.01,
        0.01,
        "buy_pressure",
    ),
)

INITIAL_PRICE = 10_000
INITIAL_CASH = 100_000.0


def _make_strategy(name: str) -> Any:
    if name == "fixed_spread":
        return FixedSpreadMarketMaker(
            half_spread_ticks=3,
            quote_size=10,
        )

    if name == "inventory_aware":
        return InventoryAwareMarketMaker(
            half_spread_ticks=3,
            quote_size=10,
            max_inventory=100,
            inventory_skew_ticks=3.0,
        )

    if name == "adaptive":
        return AdaptiveMarketMaker()

    raise ValueError(f"Unknown strategy: {name}")


def _make_agents(scenario: Scenario, seed: int) -> list[Any]:
    if scenario.agent_type == "mixed":
        return [
            RandomTrader(seed=seed + 1),
            MomentumTrader(seed=seed + 2),
            LiquidityTaker(seed=seed + 3),
        ]

    if scenario.agent_type == "momentum":
        return [
            MomentumTrader(seed=seed + 1, quantity=4)
        ]

    if scenario.agent_type == "liquidity":
        return [
            LiquidityTaker(
                seed=seed + 1,
                min_quantity=2,
                max_quantity=8,
            )
        ]

    if scenario.agent_type == "informed":
        return [
            InformedTrader(
                private_fair_value=INITIAL_PRICE + 25,
                seed=seed + 1,
                quantity=4,
                edge_threshold=15.0,
            )
        ]

    if scenario.agent_type == "buy_pressure":
        return [
            InformedTrader(
                private_fair_value=INITIAL_PRICE + 300,
                seed=seed + 1,
                quantity=150,
                edge_threshold=1.0,
            )
        ]

    raise ValueError(f"Unknown agent type: {scenario.agent_type}")


def _max_drawdown(equity_curve: list[float]) -> float:
    if not equity_curve:
        return 0.0

    peak = equity_curve[0]
    worst = 0.0

    for equity in equity_curve:
        peak = max(peak, equity)

        if peak > 0:
            worst = max(
                worst,
                (peak - equity) / peak,
            )

    return worst


def _sharpe_ratio(equity_curve: list[float]) -> float:
    returns = [
        (current - previous) / previous
        for previous, current in zip(
            equity_curve,
            equity_curve[1:],
        )
        if previous > 0
    ]

    if len(returns) < 2:
        return 0.0

    mean_return = sum(returns) / len(returns)

    variance = sum(
        (value - mean_return) ** 2
        for value in returns
    ) / (len(returns) - 1)

    standard_deviation = math.sqrt(variance)

    if standard_deviation == 0:
        return 0.0

    return mean_return / standard_deviation


def _inventory_history(engine: ExecutionEngine) -> list[int]:
    inventory = 0
    history: list[int] = []

    for fill in engine.ledger.fills:
        if fill.side == "BUY":
            inventory += fill.quantity
        else:
            inventory -= fill.quantity

        history.append(inventory)

    return history


def run_single_benchmark(
    strategy_name: str,
    scenario: Scenario,
    seed: int,
    steps: int = 200,
) -> dict[str, Any]:

    if isinstance(steps, bool) or not isinstance(steps, int) or steps <= 0:
        raise ValueError("steps must be a positive integer")

    exchange_config = ExchangeConfig(
        initial_price=INITIAL_PRICE,
        volatility=scenario.volatility,
        liquidity_levels=scenario.liquidity_levels,
        base_quantity=scenario.base_quantity,
        tick_size=1,
        jump_probability=scenario.jump_probability,
        jump_scale=scenario.jump_scale,
    )

    exchange = SimulatedExchange(
        config=exchange_config,
        seed=seed,
    )

    risk_manager = RiskManager(
        RiskConfig(
            max_inventory=100,
            max_order_quantity=20,
            max_notional_exposure=1_000_000.0,
            max_loss=5_000.0,
            max_drawdown=0.10,
            max_volatility=0.045,
        )
    )

    engine = ExecutionEngine(
        exchange=exchange,
        initial_cash=INITIAL_CASH,
        fee_rate_bps=1.0,
        risk_manager=risk_manager,
    )

    strategy = _make_strategy(strategy_name)
    agents = _make_agents(scenario, seed)

    market_data = MarketDataProcessor(window=20)
    toxicity_detector = ToxicityDetector()

    equity_curve = [INITIAL_CASH]
    spreads: list[float] = []
    inventory_exposure_samples: list[float] = []

    submitted_quantity = 0
    executed_quantity = 0
    total_fills = 0
    risk_rejections = 0
    toxic_observations = 0

    max_abs_trade_imbalance = 0.0
    max_toxicity_score = 0.0

    pending_signed_trade_volume = 0.0
    pending_total_trade_volume = 0.0

    completed_steps = 0

    # New diagnostic fields.
    halt_reasons: list[str] = []
    halt_step: int | None = None

    for step in range(steps):
        exchange.advance_market()
        snapshot = exchange.snapshot()

        mid_price = float(
            snapshot["mid_price"] or exchange.reference_price
        )

        observation = market_data.update(
            snapshot,
            signed_trade_volume=pending_signed_trade_volume,
            total_trade_volume=pending_total_trade_volume,
        )

        pending_signed_trade_volume = 0.0
        pending_total_trade_volume = 0.0

        toxicity = toxicity_detector.observe(
            book_imbalance=observation.order_book_imbalance,
            trade_imbalance=observation.trade_imbalance,
            volatility=observation.volatility,
        )

        max_abs_trade_imbalance = max(
            max_abs_trade_imbalance,
            abs(observation.trade_imbalance),
        )

        max_toxicity_score = max(
            max_toxicity_score,
            toxicity.score,
        )

        if toxicity.is_toxic:
            toxic_observations += 1

        quote = strategy.generate_quote(
            observation,
            engine.inventory,
            best_bid=snapshot["best_bid"],
            best_ask=snapshot["best_ask"],
        )

        execution = engine.place_quotes(
            quote,
            mid_price=mid_price,
            volatility=observation.volatility,
            toxicity=toxicity,
        )

        decision = execution.risk_decision

        if (
            decision is not None
            and decision.approved
            and decision.quote is not None
        ):
            approved_quote = decision.quote

            submitted_quantity += (
                approved_quote.bid_size + approved_quote.ask_size
            )

            spreads.append(
                float(
                    approved_quote.ask_price
                    - approved_quote.bid_price
                )
            )

        if decision is not None and not decision.approved:
            risk_rejections += 1

        # Capture exact hard-stop reasons.
        if decision is not None and decision.halted:
            halt_reasons.extend(decision.reasons)
            halt_step = step + 1

        for fill in execution.new_fills:
            executed_quantity += fill.quantity
            total_fills += 1
            toxicity_detector.record_fill()

        for agent in agents:
            agent_trades = agent.act(exchange)

            for trade in agent_trades:
                if trade.buy_order_id.startswith(f"{agent.name}-"):
                    pending_signed_trade_volume += trade.quantity

                elif trade.sell_order_id.startswith(f"{agent.name}-"):
                    pending_signed_trade_volume -= trade.quantity

                pending_total_trade_volume += trade.quantity

            agent_execution = engine.process_new_trades()

            for fill in agent_execution.new_fills:
                executed_quantity += fill.quantity
                total_fills += 1
                toxicity_detector.record_fill()

        equity = engine.record_equity(
            float(exchange.mid_price)
        )

        equity_curve.append(equity)
        completed_steps += 1

        inventory_exposure_samples.append(
            abs(
                engine.inventory * float(exchange.mid_price)
            )
        )

        if engine.risk_manager.halted:
            engine.cancel_quotes()
            break

    final_mid = float(exchange.mid_price)
    final_equity = engine.ledger.marked_equity(final_mid)
    net_pnl = final_equity - INITIAL_CASH

    quote_volume_execution_ratio = (
        executed_quantity / submitted_quantity
        if submitted_quantity > 0
        else 0.0
    )

    inventory_history = _inventory_history(engine)

    return {
        "strategy": strategy_name,
        "scenario": scenario.name,
        "seed": seed,
        "steps_requested": steps,
        "steps_completed": completed_steps,
        "final_equity": round(final_equity, 6),
        "net_pnl": round(net_pnl, 6),
        "realized_pnl": round(engine.ledger.realized_pnl, 6),
        "fees_paid": round(engine.ledger.fees_paid, 6),
        "final_inventory": engine.inventory,
        "max_inventory": max(
            (abs(value) for value in inventory_history),
            default=0,
        ),
        "max_drawdown": round(
            _max_drawdown(equity_curve),
            8,
        ),
        "sharpe_ratio": round(
            _sharpe_ratio(equity_curve),
            8,
        ),
        "submitted_quantity": submitted_quantity,
        "executed_quantity": executed_quantity,
        "quote_volume_execution_ratio": round(
            quote_volume_execution_ratio,
            8,
        ),
        "fill_rate": round(
            quote_volume_execution_ratio,
            8,
        ),
        "fill_count": total_fills,
        "average_quoted_spread": round(
            sum(spreads) / len(spreads) if spreads else 0.0,
            6,
        ),
        "average_inventory_exposure": round(
            (
                sum(inventory_exposure_samples)
                / len(inventory_exposure_samples)
            )
            if inventory_exposure_samples
            else 0.0,
            6,
        ),
        "risk_rejections": risk_rejections,
        "toxic_observations": toxic_observations,
        "max_abs_trade_imbalance": round(
            max_abs_trade_imbalance,
            6,
        ),
        "max_toxicity_score": round(
            max_toxicity_score,
            6,
        ),
        "risk_halted": engine.risk_manager.halted,
        "halt_reasons": sorted(set(halt_reasons)),
        "primary_halt_reason": (
            halt_reasons[0] if halt_reasons else None
        ),
        "halt_step": halt_step,
    }


def run_benchmarks(
    steps: int = 200,
    seeds: tuple[int, ...] = (11, 22, 33),
    output_dir: str | Path = "results",
) -> list[dict[str, Any]]:

    if isinstance(steps, bool) or not isinstance(steps, int) or steps <= 0:
        raise ValueError("steps must be a positive integer")

    if not seeds:
        raise ValueError("At least one seed is required")

    if any(
        isinstance(seed, bool) or not isinstance(seed, int)
        for seed in seeds
    ):
        raise ValueError("Every seed must be an integer")

    strategies = (
        "fixed_spread",
        "inventory_aware",
        "adaptive",
    )

    results: list[dict[str, Any]] = []

    for scenario in SCENARIOS:
        for seed in seeds:
            for strategy_name in strategies:
                results.append(
                    run_single_benchmark(
                        strategy_name=strategy_name,
                        scenario=scenario,
                        seed=seed,
                        steps=steps,
                    )
                )

    if not results:
        raise RuntimeError("No benchmark results were generated.")

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)

    csv_path = destination / "benchmark_results.csv"

    with csv_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(results[0].keys()),
        )
        writer.writeheader()
        writer.writerows(results)

    json_path = destination / "benchmark_results.json"

    json_path.write_text(
        json.dumps(
            {
                "steps_per_run": steps,
                "seeds": list(seeds),
                "scenario_count": len(SCENARIOS),
                "strategy_count": len(strategies),
                "results": results,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    write_aggregate_reports(
        results=results,
        output_dir=destination,
    )

    # Summarize halt reasons across all benchmark runs.
    halt_counts: Counter[str] = Counter()

    for result in results:
        for reason in result["halt_reasons"]:
            halt_counts[reason] += 1

    halted_runs = sum(
        1 for result in results if result["risk_halted"]
    )

    print("\n========== RISK HALT DIAGNOSTICS ==========")
    print(f"Total runs: {len(results)}")
    print(f"Halted runs: {halted_runs}")
    print(f"Completed without halt: {len(results) - halted_runs}")

    print("\nHalt reason | Number of occurrences")

    if halt_counts:
        for reason, count in sorted(halt_counts.items()):
            print(f"{reason} | {count}")
    else:
        print("No risk halts recorded.")

    print("\nIndividual halt details:")

    for result in results:
        if result["risk_halted"]:
            print(
                f"{result['strategy']} | "
                f"{result['scenario']} | "
                f"seed={result['seed']} | "
                f"step={result['halt_step']} | "
                f"reason={','.join(result['halt_reasons'])}"
            )

    print("===========================================\n")

    return results


def main() -> None:
    parser = argparse.ArgumentParser(
        description="MarketMind reproducible strategy benchmark"
    )

    parser.add_argument(
        "--steps",
        type=int,
        default=200,
    )

    parser.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=[11, 22, 33],
    )

    parser.add_argument(
        "--output",
        default="results",
    )

    args = parser.parse_args()

    results = run_benchmarks(
        steps=args.steps,
        seeds=tuple(args.seeds),
        output_dir=args.output,
    )

    print(f"Completed {len(results)} benchmark runs.")
    print(f"Results saved to: {Path(args.output).resolve()}")

    print(
        "\nStrategy | Scenario | Seed | Net P&L | "
        "Max Drawdown | Quote-Volume Execution Ratio"
    )

    for row in results:
        print(
            f"{row['strategy']} | "
            f"{row['scenario']} | "
            f"{row['seed']} | "
            f"{row['net_pnl']:.2f} | "
            f"{row['max_drawdown']:.4f} | "
            f"{row['quote_volume_execution_ratio']:.4f}"
        )


if __name__ == "__main__":
    main()
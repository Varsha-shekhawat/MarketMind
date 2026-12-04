from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# Add the MarketMind project root to Python's import path.
ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agents.competing_agents import (
    LiquidityTaker,
    MomentumTrader,
    RandomTrader,
)
from src.execution.execution_engine import ExecutionEngine
from src.market.market_data import MarketDataProcessor
from src.market.simulator import ExchangeConfig, SimulatedExchange
from src.risk.risk_manager import RiskConfig, RiskManager
from src.risk.toxicity import ToxicityDetector
from src.strategy.market_maker import AdaptiveMarketMaker


RESULTS_DIR = ROOT / "results"

RAW_CSV = RESULTS_DIR / "benchmark_results.csv"
AGGREGATE_CSV = RESULTS_DIR / "aggregate_results.csv"
REPORT_MD = RESULTS_DIR / "benchmark_report.md"

INITIAL_PRICE = 10_000
INITIAL_CASH = 100_000.0


st.set_page_config(
    page_title="MarketMind | Trading Intelligence",
    page_icon="📈",
    layout="wide",
)


st.markdown(
    """
    <style>
    .main-header {
        font-size: 2.2rem;
        font-weight: 750;
        letter-spacing: -1px;
    }
    .sub-header {
        color: #8b95a5;
        font-size: 0.95rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load_csv(path_string: str, modified_time: float) -> pd.DataFrame:
    return pd.read_csv(path_string)


def load_data(path: Path):
    if not path.exists():
        return None
    return load_csv(str(path), path.stat().st_mtime)


def create_live_session(seed: int = 42) -> dict:
    """Create a fresh, reproducible live simulation session."""

    exchange_config = ExchangeConfig(
        initial_price=INITIAL_PRICE,
        volatility=0.003,
        liquidity_levels=5,
        base_quantity=20,
        tick_size=1,
        jump_probability=0.02,
        jump_scale=0.015,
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

    return {
        "exchange": exchange,
        "engine": engine,
        "strategy": AdaptiveMarketMaker(),
        "market_data": MarketDataProcessor(window=20),
        "toxicity": ToxicityDetector(),
        "agents": [
            RandomTrader(seed=seed + 1),
            MomentumTrader(seed=seed + 2),
            LiquidityTaker(seed=seed + 3),
        ],
        "pending_signed_volume": 0.0,
        "pending_total_volume": 0.0,
        "history": [],
        "fills": [],
        "risk_rejections": 0,
        "toxic_observations": 0,
        "last_decision": "Waiting for first simulation step",
        "last_toxicity": 0.0,
        "last_observation": None,
        "last_quote": None,
        "last_mid": float(INITIAL_PRICE),
        "last_snapshot": None,
        "seed": seed,
    }


def record_fills(session: dict, fills) -> None:
    """Store actual fills returned by the execution engine."""

    for fill in fills:
        session["fills"].append(
            {
                "trade_id": fill.trade_id,
                "side": fill.side,
                "price": fill.price,
                "quantity": fill.quantity,
                "notional": fill.notional,
                "fee": fill.fee,
            }
        )

        session["toxicity"].record_fill()


def advance_one_step(session: dict) -> None:
    """Advance the exchange, quote, execute and update analytics."""

    exchange = session["exchange"]
    engine = session["engine"]

    exchange.advance_market()
    snapshot = exchange.snapshot()

    mid_price = float(
        snapshot["mid_price"] or exchange.reference_price
    )

    observation = session["market_data"].update(
        snapshot,
        signed_trade_volume=session["pending_signed_volume"],
        total_trade_volume=session["pending_total_volume"],
    )

    session["pending_signed_volume"] = 0.0
    session["pending_total_volume"] = 0.0

    toxicity = session["toxicity"].observe(
        book_imbalance=observation.order_book_imbalance,
        trade_imbalance=observation.trade_imbalance,
        volatility=observation.volatility,
    )

    if toxicity.is_toxic:
        session["toxic_observations"] += 1

    quote = session["strategy"].generate_quote(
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

    if decision is not None and decision.approved:
        session["last_decision"] = "Quote approved by risk engine"
    elif decision is not None:
        session["risk_rejections"] += 1
        session["last_decision"] = "Quote rejected by risk engine"
    else:
        session["last_decision"] = "No risk decision returned"

    session["last_quote"] = quote

    record_fills(session, execution.new_fills)

    # Competing agents interact with the same simulated exchange.
    for agent in session["agents"]:
        agent_trades = agent.act(exchange)

        for trade in agent_trades:
            if trade.buy_order_id.startswith(f"{agent.name}-"):
                session["pending_signed_volume"] += trade.quantity
            elif trade.sell_order_id.startswith(f"{agent.name}-"):
                session["pending_signed_volume"] -= trade.quantity

            session["pending_total_volume"] += trade.quantity

        agent_execution = engine.process_new_trades()
        record_fills(session, agent_execution.new_fills)

    equity = engine.record_equity(mid_price)

    session["last_mid"] = mid_price
    session["last_snapshot"] = exchange.snapshot()
    session["last_observation"] = observation
    session["last_toxicity"] = toxicity.score

    session["history"].append(
        {
            "tick": exchange.tick,
            "mid_price": mid_price,
            "best_bid": snapshot["best_bid"],
            "best_ask": snapshot["best_ask"],
            "inventory": engine.inventory,
            "cash": engine.cash,
            "equity": equity,
            "net_pnl": equity - INITIAL_CASH,
            "realized_pnl": engine.ledger.realized_pnl,
            "fees_paid": engine.ledger.fees_paid,
            "volatility": observation.volatility,
            "book_imbalance": observation.order_book_imbalance,
            "trade_imbalance": observation.trade_imbalance,
            "toxicity": toxicity.score,
            "toxic": toxicity.is_toxic,
            "risk_approved": (
                decision.approved if decision is not None else False
            ),
        }
    )


def render_live_simulation() -> None:
    st.subheader("Live Market Simulation")

    st.caption(
        "Interactive seeded simulation using the actual MarketMind "
        "exchange, adaptive strategy, execution engine and risk manager."
    )

    if "marketmind_live" not in st.session_state:
        st.session_state.marketmind_live = create_live_session()

    session = st.session_state.marketmind_live

    with st.sidebar:
        st.divider()
        st.subheader("Live Simulation Controls")

        seed = st.number_input(
            "Random seed",
            min_value=1,
            max_value=100000,
            value=42,
            step=1,
            key="live_seed",
        )

        if st.button("Reset simulation", use_container_width=True):
            st.session_state.marketmind_live = create_live_session(
                int(seed)
            )
            st.rerun()

        one_step = st.button(
            "Advance 1 tick",
            use_container_width=True,
        )

        twenty_steps = st.button(
            "Run 20 ticks",
            use_container_width=True,
            type="primary",
        )

    if one_step:
        advance_one_step(session)

    if twenty_steps:
        for _ in range(20):
            advance_one_step(session)

    engine = session["engine"]
    exchange = session["exchange"]
    history = session["history"]

    if not history:
        st.info(
            "The simulation is ready. Use the controls in the sidebar "
            "to advance the market."
        )

    current_equity = (
        history[-1]["equity"] if history else INITIAL_CASH
    )
    current_pnl = current_equity - INITIAL_CASH

    st.markdown("#### Current Market State")

    c1, c2, c3, c4, c5 = st.columns(5)

    c1.metric("Market Tick", exchange.tick)
    c2.metric("Mid Price", f"{session['last_mid']:,.2f}")
    c3.metric("Inventory", engine.inventory)
    c4.metric("Cash", f"{engine.cash:,.2f}")
    c5.metric(
        "Net P&L",
        f"{current_pnl:,.2f}",
        delta=f"{current_pnl:,.2f}",
    )

    st.divider()

    st.markdown("#### MarketMind Quote and Risk Status")

    q1, q2, q3, q4 = st.columns(4)

    quote = session["last_quote"]

    if quote is not None:
        q1.metric("Our Bid", f"{quote.bid_price:,}")
        q2.metric("Our Ask", f"{quote.ask_price:,}")
        q3.metric("Bid Size", quote.bid_size)
        q4.metric("Ask Size", quote.ask_size)
    else:
        q1.metric("Our Bid", "Waiting")
        q2.metric("Our Ask", "Waiting")
        q3.metric("Bid Size", "—")
        q4.metric("Ask Size", "—")

    status_color = (
        "green"
        if "approved" in session["last_decision"].lower()
        else "orange"
    )

    st.markdown(
        f"Risk decision: :{status_color}[{session['last_decision']}]"
    )

    if history:
        latest = history[-1]

        r1, r2, r3, r4 = st.columns(4)
        r1.metric("Volatility", f"{latest['volatility']:.5f}")
        r2.metric("Book Imbalance", f"{latest['book_imbalance']:.3f}")
        r3.metric("Trade Imbalance", f"{latest['trade_imbalance']:.3f}")
        r4.metric("Toxicity Score", f"{latest['toxicity']:.3f}")

    st.divider()

    st.markdown("#### Live Market Charts")

    if history:
        history_df = pd.DataFrame(history).set_index("tick")

        left, right = st.columns(2)

        with left:
            st.markdown("**Market Price**")
            st.line_chart(history_df[["mid_price"]])

        with right:
            st.markdown("**Portfolio Equity**")
            st.line_chart(history_df[["equity"]])

        left, right = st.columns(2)

        with left:
            st.markdown("**Inventory**")
            st.line_chart(history_df[["inventory"]])

        with right:
            st.markdown("**Toxicity Score**")
            st.line_chart(history_df[["toxicity"]])

        st.markdown("**Market Imbalance**")
        st.line_chart(
            history_df[["book_imbalance", "trade_imbalance"]]
        )

    st.divider()

    st.markdown("#### Current Order Book")

    snapshot = session["last_snapshot"]

    if snapshot is not None:
        book_left, book_right = st.columns(2)

        with book_left:
            st.markdown("**Bids**")
            bids = snapshot["bids"]
            st.dataframe(
                pd.DataFrame(bids, columns=["Price", "Quantity"]),
                use_container_width=True,
                hide_index=True,
            )

        with book_right:
            st.markdown("**Asks**")
            asks = snapshot["asks"]
            st.dataframe(
                pd.DataFrame(asks, columns=["Price", "Quantity"]),
                use_container_width=True,
                hide_index=True,
            )

    st.divider()

    st.markdown("#### Execution History")

    if session["fills"]:
        fills_df = pd.DataFrame(session["fills"])
        st.dataframe(
            fills_df.tail(50).iloc[::-1],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No MarketMind fills have been recorded yet.")

    st.divider()

    st.markdown("#### Risk Monitoring")

    risk1, risk2, risk3 = st.columns(3)

    risk1.metric("Risk Rejections", session["risk_rejections"])
    risk2.metric("Toxic Observations", session["toxic_observations"])
    risk3.metric("Fees Paid", f"{engine.ledger.fees_paid:,.2f}")

    if history:
        st.markdown("**Simulation Event History**")
        st.dataframe(
            pd.DataFrame(history).tail(50).iloc[::-1],
            use_container_width=True,
            hide_index=True,
        )

    if session["last_toxicity"] >= 0.70:
        st.warning(
            "The toxicity detector has identified a toxic market condition."
        )


def render_benchmark_dashboard() -> None:
    raw = load_data(RAW_CSV)
    aggregate = load_data(AGGREGATE_CSV)

    if raw is None:
        st.error(
            "Benchmark results not found. Run the benchmark command first."
        )
        st.code(
            "python -m src.experiments.benchmark "
            "--steps 200 --seeds 11 22 33 --output results"
        )
        return

    required_columns = {
        "strategy",
        "scenario",
        "seed",
        "net_pnl",
        "max_drawdown",
        "fill_rate",
    }

    missing = required_columns - set(raw.columns)

    if missing:
        st.error(f"Missing benchmark columns: {sorted(missing)}")
        return

    strategies = sorted(raw["strategy"].dropna().unique())
    scenarios = sorted(raw["scenario"].dropna().unique())

    with st.sidebar:
        st.divider()
        st.header("Benchmark Filters")

        selected_scenarios = st.multiselect(
            "Market scenarios",
            scenarios,
            default=scenarios,
        )

        selected_strategies = st.multiselect(
            "Strategies",
            strategies,
            default=strategies,
        )

    filtered = raw[
        raw["scenario"].isin(selected_scenarios)
        & raw["strategy"].isin(selected_strategies)
    ].copy()

    if filtered.empty:
        st.warning("No benchmark results match these filters.")
        return

    st.subheader("Performance Overview")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Benchmark Runs", len(filtered))
    c2.metric("Strategies", filtered["strategy"].nunique())
    c3.metric("Scenarios", filtered["scenario"].nunique())
    c4.metric("Average Net P&L", f"{filtered['net_pnl'].mean():,.2f}")

    st.divider()
    st.subheader("Strategy Comparison")

    summary = (
        filtered.groupby("strategy")
        .agg(
            average_pnl=("net_pnl", "mean"),
            average_drawdown=("max_drawdown", "mean"),
            average_fill_rate=("fill_rate", "mean"),
            run_count=("net_pnl", "count"),
        )
        .reset_index()
    )

    left, right = st.columns(2)

    with left:
        st.markdown("**Average Net P&L**")
        st.bar_chart(summary.set_index("strategy")[["average_pnl"]])

    with right:
        st.markdown("**Average Maximum Drawdown**")
        st.bar_chart(
            summary.set_index("strategy")[["average_drawdown"]]
        )

    st.dataframe(summary, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("Market Scenario Analysis")

    scenario_pnl = (
        filtered.groupby(["scenario", "strategy"])["net_pnl"]
        .mean()
        .unstack()
    )

    st.bar_chart(scenario_pnl)

    selected_scenario = st.selectbox(
        "Inspect a scenario",
        selected_scenarios,
    )

    scenario_data = filtered[
        filtered["scenario"] == selected_scenario
    ]

    st.dataframe(
        scenario_data.sort_values(["strategy", "seed"]),
        use_container_width=True,
        hide_index=True,
    )

    st.divider()
    st.subheader("Risk and Execution Analytics")

    risk_metrics = [
        ("average_inventory_exposure", "Average Inventory Exposure"),
        ("toxic_observations", "Toxic Observations"),
        ("risk_rejections", "Risk Rejections"),
    ]

    cols = st.columns(3)

    for col, (metric, label) in zip(cols, risk_metrics):
        if metric in filtered.columns:
            col.metric(label, f"{filtered[metric].mean():,.2f}")
        else:
            col.metric(label, "N/A")

    if "average_inventory_exposure" in filtered.columns:
        exposure = (
            filtered.groupby("strategy")["average_inventory_exposure"]
            .mean()
            .to_frame()
        )
        st.markdown("**Average Inventory Exposure by Strategy**")
        st.bar_chart(exposure)

    if "max_toxicity_score" in filtered.columns:
        toxicity = (
            filtered.groupby("strategy")["max_toxicity_score"]
            .mean()
            .to_frame()
        )
        st.markdown("**Maximum Observed Toxicity Score**")
        st.bar_chart(toxicity)

    st.divider()
    st.subheader("Seed-Level Results")

    st.dataframe(
        filtered.sort_values(["scenario", "strategy", "seed"]),
        use_container_width=True,
        hide_index=True,
    )

    st.divider()
    st.subheader("Aggregate Benchmark Reports")

    if aggregate is not None:
        st.dataframe(
            aggregate,
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Aggregate CSV is not available.")

    if REPORT_MD.exists():
        with st.expander("Read benchmark methodology and findings"):
            st.markdown(REPORT_MD.read_text(encoding="utf-8"))

    st.divider()
    st.subheader("Export Results")

    left, right = st.columns(2)

    with left:
        st.download_button(
            "Download raw benchmark CSV",
            raw.to_csv(index=False),
            file_name="marketmind_benchmark_results.csv",
            mime="text/csv",
        )

    with right:
        if aggregate is not None:
            st.download_button(
                "Download aggregate CSV",
                aggregate.to_csv(index=False),
                file_name="marketmind_aggregate_results.csv",
                mime="text/csv",
            )


st.markdown(
    '<div class="main-header">MarketMind</div>',
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="sub-header">'
    'Adaptive Adversarial Market-Making Intelligence'
    '</div>',
    unsafe_allow_html=True,
)

st.divider()

page = st.sidebar.radio(
    "Workspace",
    ["Live Simulation", "Benchmark Analytics"],
)

if page == "Live Simulation":
    render_live_simulation()
else:
    render_benchmark_dashboard()

st.divider()
st.caption(
    "MarketMind | Problem Statement 3 | "
    "Experimental simulation; no guarantee of profitability."
)


from pathlib import Path

import pandas as pd
import streamlit as st


ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"

RAW_CSV = RESULTS_DIR / "benchmark_results.csv"
AGGREGATE_CSV = RESULTS_DIR / "aggregate_results.csv"
REPORT_MD = RESULTS_DIR / "benchmark_report.md"


st.set_page_config(
    page_title="MarketMind | Trading Intelligence",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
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
def load_csv(path_string, modified_time):
    return pd.read_csv(path_string)


def load_data(path):
    if not path.exists():
        return None
    return load_csv(str(path), path.stat().st_mtime)


def metric_value(value, suffix=""):
    if pd.isna(value):
        return "N/A"
    return f"{value:,.2f}{suffix}"


st.markdown(
    '<div class="main-header">MarketMind</div>',
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="sub-header">Adaptive Adversarial Market-Making Intelligence</div>',
    unsafe_allow_html=True,
)

st.divider()


raw = load_data(RAW_CSV)
aggregate = load_data(AGGREGATE_CSV)


if raw is None:
    st.error(
        "Benchmark results were not found. "
        "Run the benchmark command from the project root first."
    )
    st.code(
        "python -m src.experiments.benchmark "
        "--steps 200 --seeds 11 22 33 --output results"
    )
    st.stop()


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
    st.error(f"Benchmark CSV is missing required columns: {sorted(missing)}")
    st.stop()


strategies = sorted(raw["strategy"].dropna().unique())
scenarios = sorted(raw["scenario"].dropna().unique())

st.sidebar.header("Dashboard Filters")

selected_scenarios = st.sidebar.multiselect(
    "Market scenarios",
    scenarios,
    default=scenarios,
)

selected_strategies = st.sidebar.multiselect(
    "Strategies",
    strategies,
    default=strategies,
)

filtered = raw[
    raw["scenario"].isin(selected_scenarios)
    & raw["strategy"].isin(selected_strategies)
].copy()

if filtered.empty:
    st.warning("No benchmark results match the selected filters.")
    st.stop()


st.sidebar.divider()
st.sidebar.caption(f"Benchmark runs displayed: {len(filtered)}")
st.sidebar.caption(f"Scenarios available: {len(scenarios)}")


# Overview metrics
st.subheader("Performance Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric("Benchmark Runs", len(filtered))
col2.metric("Strategies", filtered["strategy"].nunique())
col3.metric("Scenarios", filtered["scenario"].nunique())

mean_pnl = filtered["net_pnl"].mean()
col4.metric("Average Net P&L", metric_value(mean_pnl))


# Strategy comparison
st.divider()
st.subheader("Strategy Comparison")

strategy_summary = (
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
    st.markdown("**Average Net P&L by Strategy**")
    st.bar_chart(
        strategy_summary.set_index("strategy")[["average_pnl"]]
    )

with right:
    st.markdown("**Average Maximum Drawdown**")
    st.bar_chart(
        strategy_summary.set_index("strategy")[["average_drawdown"]]
    )

st.dataframe(
    strategy_summary,
    use_container_width=True,
    hide_index=True,
)


# Scenario analysis
st.divider()
st.subheader("Market Scenario Analysis")

scenario_pnl = (
    filtered.groupby(["scenario", "strategy"])["net_pnl"]
    .mean()
    .unstack()
)

st.markdown("**Average Net P&L across market scenarios**")
st.bar_chart(scenario_pnl)

selected_scenario = st.selectbox(
    "Inspect an individual scenario",
    selected_scenarios,
)

scenario_data = filtered[
    filtered["scenario"] == selected_scenario
]

if not scenario_data.empty:
    st.markdown(f"**Results: {selected_scenario.replace('_', ' ').title()}**")

    scenario_comparison = (
        scenario_data.groupby("strategy")
        .agg(
            average_pnl=("net_pnl", "mean"),
            average_drawdown=("max_drawdown", "mean"),
            average_fill_rate=("fill_rate", "mean"),
            runs=("seed", "count"),
        )
        .reset_index()
    )

    st.dataframe(
        scenario_comparison,
        use_container_width=True,
        hide_index=True,
    )


# Risk analytics
st.divider()
st.subheader("Risk and Execution Analytics")

risk_columns = st.columns(3)

risk_metrics = [
    ("average_inventory_exposure", "Average Inventory Exposure"),
    ("toxic_observations", "Toxic Observations"),
    ("risk_rejections", "Risk Rejections"),
]

for column, (metric, label) in zip(risk_columns, risk_metrics):
    if metric in filtered.columns:
        column.metric(
            label,
            metric_value(filtered[metric].mean()),
        )
    else:
        column.metric(label, "N/A")


if "average_inventory_exposure" in filtered.columns:
    st.markdown("**Average Inventory Exposure by Strategy**")
    exposure = (
        filtered.groupby("strategy")["average_inventory_exposure"]
        .mean()
        .to_frame()
    )
    st.bar_chart(exposure)


if "max_toxicity_score" in filtered.columns:
    st.markdown("**Maximum Observed Toxicity Score**")
    toxicity = (
        filtered.groupby("strategy")["max_toxicity_score"]
        .mean()
        .to_frame()
    )
    st.bar_chart(toxicity)


# Seed-level consistency
st.divider()
st.subheader("Seed-Level Benchmark Results")

st.caption(
    "Individual seed results help reveal whether a strategy's performance "
    "is consistent or dependent on a particular random market path."
)

seed_data = filtered.sort_values(
    ["scenario", "strategy", "seed"]
)

st.dataframe(
    seed_data,
    use_container_width=True,
    hide_index=True,
)


# Aggregate reports
st.divider()
st.subheader("Aggregate Benchmark Reports")

if aggregate is not None:
    st.markdown("**Aggregated results across random seeds**")
    st.dataframe(
        aggregate,
        use_container_width=True,
        hide_index=True,
    )
else:
    st.info("Aggregate CSV is not available yet.")

if REPORT_MD.exists():
    with st.expander("Read benchmark methodology and findings"):
        st.markdown(
            REPORT_MD.read_text(encoding="utf-8")
        )


# Downloads
st.divider()
st.subheader("Export Results")

col1, col2 = st.columns(2)

with col1:
    st.download_button(
        "Download raw benchmark CSV",
        data=raw.to_csv(index=False),
        file_name="marketmind_benchmark_results.csv",
        mime="text/csv",
    )

with col2:
    if aggregate is not None:
        st.download_button(
            "Download aggregate CSV",
            data=aggregate.to_csv(index=False),
            file_name="marketmind_aggregate_results.csv",
            mime="text/csv",
        )


st.divider()
st.caption(
    "MarketMind | Adaptive Adversarial Market-Making Agent | "
    "Experimental results are not a guarantee of profitability."
)

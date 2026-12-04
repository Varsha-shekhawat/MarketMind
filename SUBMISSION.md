# MarketMind — Competition Submission

**Problem:** Problem Statement 3 — Architect an Automated Market-Making Agent  
**Candidate:** Varsha Shekhawat  
**Institution:** VIT-AP University  
**College Roll Number:** 23BCE7221 
**GitHub Repository:** https://github.com/Varsha-shekhawat/MarketMind  
**Target Commit SHA:** [ADD FINAL COMMIT SHA]

## 1. Problem Definition

The objective is to build an automated market-making agent that generates competitive buy and sell quotes while managing inventory risk and responding to adverse selection and toxic order flow.

A market maker needs to balance quote competitiveness with the risk of holding unwanted inventory or trading against better-informed participants. MarketMind addresses this through a simulated exchange and an adaptive quoting strategy supported by independent risk controls.

## 2. Solution Approach with Use Case

MarketMind uses an adaptive pricing strategy inspired by the Avellaneda–Stoikov model. It considers inventory exposure and market conditions when generating quotes.

The system also includes fixed-spread and inventory-aware baseline strategies for comparison. A toxicity detector monitors market volatility, order-book imbalance, trade imbalance, and consecutive fills. The risk manager checks inventory, order size, notional exposure, available cash, potential losses, and other configured limits before quote placement.

A practical use case is an automated market maker operating in a volatile market. When market conditions become unfavourable, the system can adjust its quotes or restrict trading through its risk controls.

## 3. User Interface Design

A Streamlit dashboard provides an interactive interface for running simulations and viewing performance.

It displays simulation information such as inventory, cash balance, and P&L, along with benchmark results and strategy comparisons. This makes it easier to observe how the agent behaves under different market conditions.

## 4. System Architecture and Technical Approach

The project is developed in Python and divided into independent modules:

- Market: Limit order book and simulated exchange.
- Market Data: Volatility and order-flow observations.
- Strategy: Adaptive pricing and baseline market-making strategies.
- Risk: Toxicity detection and risk validation.
- Execution: Order placement, fill processing, and reconciliation.
- Analytics: Accounting, P&L, and performance metrics.
- Agents: Random, momentum, informed, and liquidity-taking participants.
- Experiments: Benchmark execution and aggregate reporting.
- Dashboard: Streamlit-based simulation and analysis interface.

NumPy and Pandas support numerical processing and analysis, while Plotly and Streamlit are used for visualization.

## 5. Invariants, Concurrency and Edge Conditions

The implementation focuses on maintaining consistent trading and accounting behaviour.

Key checks include:

- Orders follow price-time priority in the simulated order book.
- Risk checks are performed before new quotes are placed.
- Available cash and transaction fees are considered when approving buy orders.
- Executed trades are reconciled with cash and inventory.
- Previously processed trades are not counted again.
- Cash balance is checked to prevent unintended negative balances.
- Inventory and order exposure are restricted by configured risk limits.

The current simulator processes trading events sequentially. Concurrent exchange operations are not implemented.

## 6. Empirical Benchmarks and Performance Metrics

The benchmark suite completed 54 runs, covering six scenarios, three strategies, and three random seeds (11, 22, and 33), with 200 steps per run.

The adaptive strategy achieved the highest mean P&L among the three strategies in all six tested scenarios:

- High volatility: -5897.94
- Informed flow: -5331.97
- Low liquidity: -5190.08
- Normal conditions: -3845.75
- One-sided buying pressure: -5151.10
- Price jumps: -5375.13

The benchmark also records median P&L, P&L standard deviation, mean drawdown, and mean fill rate.

Although the adaptive strategy performed best relative to the two baselines in these tests, all six mean P&L values were negative. These results therefore show relative performance within the configured simulator, not profitability.

## 7. Trade-Off Analysis and Scalability Limits

The adaptive strategy responds to more market signals than the fixed-spread baseline. This can help it respond to changing market conditions, but it also results in different execution behaviour and fill rates.

For example, in normal conditions, the adaptive strategy achieved a mean P&L of -3845.75, compared with -5602.40 for fixed spread and -5094.63 for inventory aware. Its mean fill rate was also lower at 0.1473.

The current implementation uses a simulated exchange and a limited set of market scenarios. Its results depend on the simulator's assumptions, agent behaviour, transaction fees, and selected random seeds. More extensive testing, additional seeds, and out-of-sample scenarios would be needed before drawing broader conclusions. The system is not designed for live trading.

## 8. AI Assistance Audit Log

ChatGPT was used as a development assistant for debugging, reviewing implementation logic, improving tests, and preparing project documentation.

One issue arose during risk-management development: an initial cash check did not account for trades being filled during market advancement before the accounting ledger was updated. This caused a negative-cash assertion during simulation. The issue was investigated and the execution flow was updated to reconcile pending trades before evaluating new quotes.

AI-assisted suggestions were reviewed against the actual implementation and test results rather than accepted without verification. Final implementation and testing were performed in the project environment.
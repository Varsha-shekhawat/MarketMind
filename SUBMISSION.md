
# MarketMind - Competition Submission

**Problem:** Problem Statement 3 - Architect an Automated Market-Making Agent  
**Candidate:** Varsha Shekhawat  
**Institution:** VIT-AP University  
**College Roll Number:** 23BCE7221  
**GitHub Repository:** https://github.com/Varsha-shekhawat/MarketMind  
**Target Commit SHA:** 9bdea9d20c599f8612f64e4ffccf341d1e00dc5a

## 1. Problem Definition

The objective is to develop an automated market-making agent that generates competitive two-sided quotes while controlling inventory exposure and responding to adverse selection and toxic order flow. The system must balance execution opportunities against market, liquidity, and inventory risks.

## 2. Solution Approach with Use Case

MarketMind implements an adaptive pricing strategy inspired by the Avellaneda-Stoikov model. It adjusts quote prices and sizes using inventory, volatility, order-book imbalance, and trade imbalance.

Fixed-spread and inventory-aware strategies provide comparison baselines. A toxicity detector monitors market conditions and consecutive fills, while a separate risk manager enforces configured limits before quote placement.

A representative use case is an automated market maker operating in changing market conditions. It adjusts quotes as inventory and market signals change and can halt trading when risk limits are breached.

## 3. User Interface Design

A Streamlit dashboard provides an interface for running simulations and inspecting market-making performance. It presents simulation information, inventory, cash balance, P&L, and strategy comparisons using interactive visualizations.

## 4. System Architecture and Technical Approach

The project is implemented in Python with modular components:

- Market: Limit order book and simulated exchange.
- Market Data: Volatility and order-flow observations.
- Strategy: Adaptive pricing and baseline strategies.
- Risk: Toxicity detection and risk validation.
- Execution: Order placement, fill processing, and accounting reconciliation.
- Analytics: Accounting, P&L, and performance metrics.
- Agents: Random, momentum, informed, and liquidity-taking participants.
- Experiments: Reproducible benchmarks and aggregate reporting.
- Dashboard: Streamlit-based simulation interface.

NumPy and Pandas support numerical processing and analysis; Plotly and Streamlit provide visualization.

## 5. Invariants, Concurrency and Edge Conditions

The implementation includes the following safeguards:

- Price-time priority in the limit order book.
- Risk validation before quote placement.
- Order-size, inventory, notional-exposure, cash, and loss limits.
- Transaction-fee-aware accounting.
- Unique trade processing to prevent duplicate fills.
- Reconciliation of executed trades with cash and inventory.
- Input validation and recovery handling for invalid or unavailable market observations.

The simulator processes events sequentially; concurrent exchange operations are not implemented.

## 6. Empirical Benchmarks and Performance Metrics

The benchmark suite executed 54 runs across six scenarios, three strategies, and three random seeds (11, 22, and 33), with a maximum of 200 steps per run.

Mean net P&L by scenario:

| Scenario | Fixed Spread | Inventory-Aware | Adaptive |
|---|---:|---:|---:|
| Normal | -5463.41 | -5199.94 | -5251.46 |
| High Volatility | -6416.13 | -6371.41 | -6473.53 |
| Price Jumps | -5435.18 | -5590.80 | -5418.91 |
| Low Liquidity | -5686.84 | -5535.10 | -5621.93 |
| Informed Flow | -5954.19 | -5832.26 | -5130.02 |
| One-Sided Buy Pressure | -6189.49 | -5475.03 | -5078.39 |

The adaptive strategy achieved the best mean P&L in three scenarios, including informed flow and one-sided buying pressure. However, all strategies recorded negative mean P&L in every scenario.

Of the 54 runs, 53 halted due to configured risk limits. Maximum-loss breaches were recorded in 53 runs, and maximum-drawdown breaches occurred in two runs. These results demonstrate the operation of risk controls, but also show that profitability has not been established.

## 7. Trade-Off Analysis and Scalability Limits

Adaptive pricing incorporates more market signals than fixed-spread quoting, but its execution ratio can be lower because it quotes more selectively. Inventory-aware pricing provides competitive results in normal, high-volatility, and low-liquidity scenarios.

The simulator uses controlled assumptions, a limited set of competing agents, and three random seeds. Results depend on these assumptions, market behaviour, transaction fees, and risk thresholds. Further testing with more seeds, additional adversarial scenarios, and out-of-sample data is required. The implementation is a research and simulation prototype, not a validated live-trading system.

## 8. AI Assistance Audit Log

ChatGPT was used to assist with code review, debugging, test development, and documentation.

During an AI-assisted pricing-model revision, inventory validation against the configured maximum was inadvertently omitted. The existing test suite detected the regression because an inventory value above the configured limit was no longer rejected. The validation was restored, and the complete test suite subsequently passed.

AI-generated suggestions were checked against implementation behaviour and automated tests. Final execution and verification were performed in the local project environment.


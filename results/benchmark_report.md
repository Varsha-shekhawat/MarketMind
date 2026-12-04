# MarketMind Benchmark Analysis

## Methodology

- Total benchmark runs: 54
- Scenarios: 6
- Strategies: 3
- Results are aggregated across the supplied random seeds.
- P&L values are simulated outcomes, not guaranteed returns.
- Runs stop when the risk manager halts trading; no artificial post-halt equity observations are added.
- Sharpe ratio and drawdown use actual recorded equity observations.
- The best strategy is the highest mean-P&L strategy within each tested scenario.

## Aggregate Performance

| Scenario | Strategy | Mean P&L | Median P&L | P&L Std Dev | Mean Drawdown | Quote-Volume Execution Ratio |
|---|---|---:|---:|---:|---:|---:|
| high_volatility | adaptive | -6473.52 | -6314.12 | 1048.92 | 0.0647 | 0.4451 |
| high_volatility | fixed_spread | -6416.13 | -6304.12 | 919.85 | 0.0642 | 0.4423 |
| high_volatility | inventory_aware | -6371.41 | -6304.12 | 851.63 | 0.0637 | 0.4409 |
| informed_flow | adaptive | -5130.02 | -5145.04 | 122.70 | 0.0513 | 0.2598 |
| informed_flow | fixed_spread | -5954.19 | -6099.41 | 530.90 | 0.0754 | 0.4476 |
| informed_flow | inventory_aware | -5832.26 | -5834.91 | 329.80 | 0.0583 | 0.4513 |
| low_liquidity | adaptive | -5621.93 | -5535.00 | 507.83 | 0.0562 | 0.2951 |
| low_liquidity | fixed_spread | -5686.85 | -5194.09 | 951.76 | 0.0569 | 0.4330 |
| low_liquidity | inventory_aware | -5535.10 | -5106.49 | 802.20 | 0.0554 | 0.4536 |
| normal | adaptive | -5251.46 | -5037.11 | 1401.58 | 0.0529 | 0.2350 |
| normal | fixed_spread | -5463.41 | -5243.81 | 528.52 | 0.0554 | 0.3447 |
| normal | inventory_aware | -5199.94 | -5228.66 | 185.50 | 0.0520 | 0.3456 |
| one_sided_buy_pressure | adaptive | -5078.39 | -5055.62 | 71.05 | 0.0508 | 0.2582 |
| one_sided_buy_pressure | fixed_spread | -6189.49 | -6330.70 | 542.93 | 0.0760 | 0.4595 |
| one_sided_buy_pressure | inventory_aware | -5475.03 | -5555.53 | 346.40 | 0.0548 | 0.4503 |
| price_jumps | adaptive | -5418.91 | -5563.48 | 325.57 | 0.0556 | 0.3404 |
| price_jumps | fixed_spread | -5435.18 | -5524.31 | 358.60 | 0.0544 | 0.4431 |
| price_jumps | inventory_aware | -5590.80 | -5590.75 | 103.08 | 0.0559 | 0.4458 |

## Best Relative Strategy by Scenario

| Scenario | Strategy | Mean P&L | Mean Drawdown | Quote-Volume Execution Ratio |
|---|---|---:|---:|---:|
| high_volatility | inventory_aware | -6371.41 | 0.0637 | 0.4409 |
| informed_flow | adaptive | -5130.02 | 0.0513 | 0.2598 |
| low_liquidity | inventory_aware | -5535.10 | 0.0554 | 0.4536 |
| normal | inventory_aware | -5199.94 | 0.0520 | 0.3456 |
| one_sided_buy_pressure | adaptive | -5078.39 | 0.0508 | 0.2582 |
| price_jumps | adaptive | -5418.91 | 0.0556 | 0.3404 |

## Adaptive Strategy vs Baselines

Positive differences mean adaptive achieved higher mean P&L. Negative differences mean it underperformed.

| Scenario | Adaptive P&L | vs Fixed Spread | vs Inventory Aware |
|---|---:|---:|---:|
| high_volatility | -6473.52 | -57.39 | -102.12 |
| informed_flow | -5130.02 | 824.17 | 702.24 |
| low_liquidity | -5621.93 | 64.91 | -86.84 |
| normal | -5251.46 | 211.95 | -51.52 |
| one_sided_buy_pressure | -5078.39 | 1111.10 | 396.64 |
| price_jumps | -5418.91 | 16.27 | 171.89 |

## Interpretation Notes

- A relative winner is not necessarily profitable.
- Negative mean P&L indicates a loss under the tested simulation.
- P&L standard deviation measures variation across seeds.
- Drawdown measures peak-to-trough decline over actual recorded equity observations.
- Quote-volume execution ratio is executed quantity divided by the cumulative approved bid-and-ask quote quantity submitted at each quote refresh. Replaced quote quantities remain in the denominator; this is not a conventional per-order fill rate.
- Average inventory exposure is the mean absolute inventory marked at the reference price over actual trading observations.
- These results apply only to the configured simulator, scenarios, seeds, and run lengths.
- More seeds and out-of-sample scenarios are required before making broad generalization claims.

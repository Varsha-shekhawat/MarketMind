# MarketMind Benchmark Analysis

## Methodology

- Total benchmark runs: 54
- Scenarios: 6
- Strategies: 3
- Results are aggregated across the supplied random seeds.
- P&L values are simulated outcomes, not guaranteed returns.
- The best strategy is the highest mean-P&L strategy within each tested scenario.

## Aggregate Performance

| Scenario | Strategy | Mean P&L | Median P&L | P&L Std Dev | Mean Drawdown | Mean Fill Rate |
|---|---|---:|---:|---:|---:|---:|
| high_volatility | adaptive | -7806.66 | -6166.21 | 3431.32 | 0.0781 | 0.4011 |
| high_volatility | fixed_spread | -8177.44 | -6923.80 | 3414.59 | 0.0818 | 0.5000 |
| high_volatility | inventory_aware | -8288.36 | -7434.93 | 3235.75 | 0.0829 | 0.4986 |
| informed_flow | adaptive | -5449.99 | -5316.80 | 485.00 | 0.0545 | 0.2596 |
| informed_flow | fixed_spread | -6397.51 | -6266.30 | 607.69 | 0.0682 | 0.4605 |
| informed_flow | inventory_aware | -6017.31 | -6022.27 | 121.53 | 0.0602 | 0.4549 |
| low_liquidity | adaptive | -5641.11 | -5472.83 | 438.28 | 0.0564 | 0.2809 |
| low_liquidity | fixed_spread | -7062.83 | -7667.67 | 1255.12 | 0.0725 | 0.4593 |
| low_liquidity | inventory_aware | -5598.51 | -5270.15 | 739.76 | 0.0560 | 0.4601 |
| normal | adaptive | -4589.59 | -4132.15 | 958.47 | 0.0464 | 0.1513 |
| normal | fixed_spread | -5400.34 | -5291.37 | 420.69 | 0.0540 | 0.3711 |
| normal | inventory_aware | -5268.38 | -5385.82 | 205.96 | 0.0527 | 0.3469 |
| one_sided_buy_pressure | adaptive | -5395.15 | -5389.50 | 276.87 | 0.0549 | 0.2531 |
| one_sided_buy_pressure | fixed_spread | -5824.56 | -5493.79 | 845.51 | 0.0615 | 0.4541 |
| one_sided_buy_pressure | inventory_aware | -5319.76 | -5301.24 | 64.26 | 0.0532 | 0.4431 |
| price_jumps | adaptive | -5434.83 | -5482.19 | 270.47 | 0.0543 | 0.2850 |
| price_jumps | fixed_spread | -6105.15 | -6217.91 | 300.00 | 0.0724 | 0.4399 |
| price_jumps | inventory_aware | -6158.90 | -5673.95 | 1224.07 | 0.0616 | 0.4512 |

## Best Relative Strategy by Scenario

| Scenario | Strategy | Mean P&L | Mean Drawdown | Mean Fill Rate |
|---|---|---:|---:|---:|
| high_volatility | adaptive | -7806.66 | 0.0781 | 0.4011 |
| informed_flow | adaptive | -5449.99 | 0.0545 | 0.2596 |
| low_liquidity | inventory_aware | -5598.51 | 0.0560 | 0.4601 |
| normal | adaptive | -4589.59 | 0.0464 | 0.1513 |
| one_sided_buy_pressure | inventory_aware | -5319.76 | 0.0532 | 0.4431 |
| price_jumps | adaptive | -5434.83 | 0.0543 | 0.2850 |

## Adaptive Strategy vs Baselines

Positive differences mean adaptive achieved higher mean P&L. Negative differences mean it underperformed.

| Scenario | Adaptive P&L | vs Fixed Spread | vs Inventory Aware |
|---|---:|---:|---:|
| high_volatility | -7806.66 | 370.78 | 481.71 |
| informed_flow | -5449.99 | 947.52 | 567.32 |
| low_liquidity | -5641.11 | 1421.72 | -42.60 |
| normal | -4589.59 | 810.75 | 678.78 |
| one_sided_buy_pressure | -5395.15 | 429.42 | -75.38 |
| price_jumps | -5434.83 | 670.31 | 724.07 |

## Interpretation Notes

- A relative winner is not necessarily profitable.
- Negative mean P&L indicates a loss under the tested simulation.
- P&L standard deviation measures variation across seeds.
- Drawdown measures peak-to-trough equity decline.
- Fill rate measures executed quantity divided by approved submitted quote quantity.
- These results apply only to the configured simulator, scenarios, seeds, and run lengths.
- More seeds and out-of-sample scenarios are required before making broad generalization claims.

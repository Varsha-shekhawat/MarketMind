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
| high_volatility | adaptive | -5897.94 | -6124.14 | 573.75 | 0.0590 | 0.3337 |
| high_volatility | fixed_spread | -6429.47 | -6314.12 | 915.19 | 0.0643 | 0.4423 |
| high_volatility | inventory_aware | -6381.74 | -6314.12 | 842.17 | 0.0638 | 0.4409 |
| informed_flow | adaptive | -5331.97 | -5353.70 | 311.11 | 0.0533 | 0.2746 |
| informed_flow | fixed_spread | -5964.04 | -5597.46 | 1017.37 | 0.0750 | 0.4563 |
| informed_flow | inventory_aware | -5421.93 | -5190.54 | 579.94 | 0.0542 | 0.4459 |
| low_liquidity | adaptive | -5190.08 | -5250.61 | 160.89 | 0.0519 | 0.2652 |
| low_liquidity | fixed_spread | -5207.78 | -5187.75 | 45.54 | 0.0521 | 0.4678 |
| low_liquidity | inventory_aware | -5332.23 | -5079.77 | 481.66 | 0.0533 | 0.4589 |
| normal | adaptive | -3845.75 | -3567.69 | 967.97 | 0.0392 | 0.1473 |
| normal | fixed_spread | -5602.40 | -5560.57 | 624.25 | 0.0567 | 0.3614 |
| normal | inventory_aware | -5094.63 | -5094.24 | 82.42 | 0.0509 | 0.3515 |
| one_sided_buy_pressure | adaptive | -5151.10 | -5130.74 | 84.40 | 0.0527 | 0.2302 |
| one_sided_buy_pressure | fixed_spread | -5282.60 | -5247.43 | 260.91 | 0.0665 | 0.4521 |
| one_sided_buy_pressure | inventory_aware | -5307.16 | -5367.99 | 167.64 | 0.0531 | 0.4512 |
| price_jumps | adaptive | -5375.13 | -5319.00 | 357.67 | 0.0538 | 0.2865 |
| price_jumps | fixed_spread | -5517.18 | -5564.31 | 339.66 | 0.0552 | 0.4431 |
| price_jumps | inventory_aware | -5600.47 | -5622.75 | 107.33 | 0.0560 | 0.4458 |

## Best Relative Strategy by Scenario

| Scenario | Strategy | Mean P&L | Mean Drawdown | Mean Fill Rate |
|---|---|---:|---:|---:|
| high_volatility | adaptive | -5897.94 | 0.0590 | 0.3337 |
| informed_flow | adaptive | -5331.97 | 0.0533 | 0.2746 |
| low_liquidity | adaptive | -5190.08 | 0.0519 | 0.2652 |
| normal | adaptive | -3845.75 | 0.0392 | 0.1473 |
| one_sided_buy_pressure | adaptive | -5151.10 | 0.0527 | 0.2302 |
| price_jumps | adaptive | -5375.13 | 0.0538 | 0.2865 |

## Adaptive Strategy vs Baselines

Positive differences mean adaptive achieved higher mean P&L. Negative differences mean it underperformed.

| Scenario | Adaptive P&L | vs Fixed Spread | vs Inventory Aware |
|---|---:|---:|---:|
| high_volatility | -5897.94 | 531.52 | 483.80 |
| informed_flow | -5331.97 | 632.07 | 89.96 |
| low_liquidity | -5190.08 | 17.71 | 142.15 |
| normal | -3845.75 | 1756.64 | 1248.88 |
| one_sided_buy_pressure | -5151.10 | 131.49 | 156.05 |
| price_jumps | -5375.13 | 142.05 | 225.34 |

## Interpretation Notes

- A relative winner is not necessarily profitable.
- Negative mean P&L indicates a loss under the tested simulation.
- P&L standard deviation measures variation across seeds.
- Drawdown measures peak-to-trough equity decline.
- Fill rate measures executed quantity divided by approved submitted quote quantity.
- These results apply only to the configured simulator, scenarios, seeds, and run lengths.
- More seeds and out-of-sample scenarios are required before making broad generalization claims.


from __future__ import annotations

import math
from dataclasses import dataclass, replace

from src.strategy.pricing import Quote
from src.risk.toxicity import ToxicityResult


@dataclass(frozen=True)
class RiskConfig:
    max_inventory: int = 100
    max_order_quantity: int = 20
    max_notional_exposure: float = 1_000_000.0
    max_loss: float = 5_000.0
    max_drawdown: float = 0.10
    max_volatility: float = 0.05
    toxic_size_factor: float = 0.25
    toxic_spread_multiplier: float = 2.0


@dataclass(frozen=True)
class RiskDecision:
    approved: bool
    quote: Quote | None
    halted: bool
    reasons: tuple[str, ...]
    toxicity_score: float


class RiskManager:
    """Independent final authority for market-maker quote approval."""

    def __init__(self, config: RiskConfig | None = None) -> None:
        self.config = config or RiskConfig()
        self._validate_config()
        self.halted = False

    def _validate_config(self) -> None:
        c = self.config

        if c.max_inventory <= 0 or c.max_order_quantity <= 0:
            raise ValueError("Inventory and order limits must be positive.")

        if not math.isfinite(c.max_notional_exposure) or c.max_notional_exposure <= 0:
            raise ValueError("Maximum notional exposure must be positive.")

        if not math.isfinite(c.max_loss) or c.max_loss <= 0:
            raise ValueError("Maximum loss must be positive.")

        if not 0 < c.max_drawdown <= 1:
            raise ValueError("Maximum drawdown must be in (0, 1].")

        if not math.isfinite(c.max_volatility) or c.max_volatility <= 0:
            raise ValueError("Maximum volatility must be positive.")

        if not 0 < c.toxic_size_factor <= 1:
            raise ValueError("Toxic size factor must be in (0, 1].")

        if (
            not math.isfinite(c.toxic_spread_multiplier)
            or c.toxic_spread_multiplier < 1
        ):
            raise ValueError("Toxic spread multiplier must be at least 1.")

    def evaluate(
        self,
        quote: Quote,
        inventory: int,
        mid_price: float,
        volatility: float,
        current_pnl: float = 0.0,
        current_equity: float | None = None,
        peak_equity: float | None = None,
        toxicity: ToxicityResult | None = None,
        available_cash: float | None = None,
        fee_rate_bps: float = 1.0,
    ) -> RiskDecision:
        """Validate and constrain a strategy quote before exchange submission."""

        c = self.config

        if self.halted:
            return RiskDecision(
                False, None, True, ("trading_halted",), 0.0
            )

        if isinstance(inventory, bool) or not isinstance(inventory, int):
            raise ValueError("Inventory must be an integer.")

        if not math.isfinite(mid_price) or mid_price <= 0:
            raise ValueError("Mid-price must be positive and finite.")

        if not math.isfinite(volatility) or volatility < 0:
            raise ValueError("Volatility must be finite and non-negative.")

        if not math.isfinite(current_pnl):
            raise ValueError("P&L must be finite.")

        if not math.isfinite(fee_rate_bps) or fee_rate_bps < 0:
            raise ValueError("Fee rate must be finite and non-negative.")

        if available_cash is not None and (
            not math.isfinite(available_cash) or available_cash < 0
        ):
            raise ValueError("Available cash must be finite and non-negative.")

        if current_equity is not None or peak_equity is not None:
            if current_equity is None or peak_equity is None:
                raise ValueError("Provide both current and peak equity.")

            if (
                not math.isfinite(current_equity)
                or not math.isfinite(peak_equity)
                or current_equity <= 0
                or peak_equity <= 0
            ):
                raise ValueError("Equity values must be positive and finite.")

        toxicity_score = toxicity.score if toxicity is not None else 0.0

        if not math.isfinite(toxicity_score) or not 0 <= toxicity_score <= 1:
            raise ValueError("Toxicity score must be between 0 and 1.")

        hard_reasons: list[str] = []

        if abs(inventory) > c.max_inventory:
            hard_reasons.append("inventory_limit_breached")

        if current_pnl <= -c.max_loss:
            hard_reasons.append("maximum_loss_reached")

        if volatility >= c.max_volatility:
            hard_reasons.append("volatility_limit_reached")

        if current_equity is not None and peak_equity is not None:
            drawdown = (peak_equity - current_equity) / peak_equity

            if drawdown >= c.max_drawdown:
                hard_reasons.append("maximum_drawdown_reached")

        if hard_reasons:
            self.halted = True
            return RiskDecision(
                False, None, True, tuple(hard_reasons), toxicity_score
            )

        reasons: list[str] = []

        notional_inventory_cap = math.floor(
            c.max_notional_exposure / mid_price
        )
        effective_cap = min(c.max_inventory, notional_inventory_cap)

        if effective_cap <= 0:
            self.halted = True
            return RiskDecision(
                False, None, True, ("notional_limit_reached",), toxicity_score
            )

        bid_capacity = max(0, effective_cap - inventory)
        ask_capacity = max(0, effective_cap + inventory)

        bid_size = min(
            quote.bid_size,
            c.max_order_quantity,
            bid_capacity,
        )

        ask_size = min(
            quote.ask_size,
            c.max_order_quantity,
            ask_capacity,
        )

        if bid_size < quote.bid_size:
            reasons.append("bid_size_reduced_by_inventory_or_order_limit")

        if ask_size < quote.ask_size:
            reasons.append("ask_size_reduced_by_inventory_or_order_limit")

        bid_price = quote.bid_price
        ask_price = quote.ask_price

        if toxicity is not None and toxicity.is_toxic:
            bid_size = math.floor(bid_size * c.toxic_size_factor)
            ask_size = math.floor(ask_size * c.toxic_size_factor)

            half_spread = max(
                1,
                math.ceil(
                    quote.half_spread * c.toxic_spread_multiplier
                ),
            )

            bid_price = max(
                1,
                math.floor(quote.reservation_price - half_spread),
            )

            ask_price = max(
                bid_price + 1,
                math.ceil(quote.reservation_price + half_spread),
            )

            reasons.append("toxic_flow_defensive_mode")

        # Enforce cash affordability after all price and size adjustments.
        if available_cash is not None and bid_size > 0:
            cost_per_unit = bid_price * (1.0 + fee_rate_bps / 10_000.0)

            affordable_bid_size = math.floor(
                available_cash / cost_per_unit
            )

            if affordable_bid_size < bid_size:
                bid_size = max(0, affordable_bid_size)
                reasons.append("bid_size_reduced_by_available_cash")

        if bid_size == 0:
            reasons.append("bid_disabled_by_risk_limits")

        if ask_size == 0:
            reasons.append("ask_disabled_by_risk_limits")

        approved_quote = replace(
            quote,
            bid_price=bid_price,
            ask_price=ask_price,
            bid_size=bid_size,
            ask_size=ask_size,
        )

        return RiskDecision(
            approved=True,
            quote=approved_quote,
            halted=False,
            reasons=tuple(reasons),
            toxicity_score=toxicity_score,
        )

    def resume(self) -> None:
        """Explicitly resume after an external safety review."""
        self.halted = False

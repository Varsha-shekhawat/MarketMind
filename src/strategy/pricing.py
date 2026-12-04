
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class PricingConfig:
    gamma: float = 0.01
    liquidity_k: float = 1.5
    horizon: float = 1.0

    base_half_spread_ticks: float = 1.0
    volatility_multiplier: float = 0.5
    max_half_spread_ticks: float = 20.0

    max_inventory: int = 100
    inventory_skew_ticks_per_unit: float = 0.5
    max_inventory_skew_ticks: float = 20.0

    max_imbalance_shift_ticks: float = 2.0

    base_quote_size: int = 10
    max_quote_size: int = 20


@dataclass(frozen=True)
class Quote:
    bid_price: int
    ask_price: int
    bid_size: int
    ask_size: int
    reservation_price: float
    half_spread: float


class AdaptivePricingModel:
    """Calculates adaptive market-making quotes using market conditions."""

    def __init__(self, config: PricingConfig | None = None):
        self.config = config or PricingConfig()
        self._validate_config()

    def _validate_config(self) -> None:
        config = self.config

        if config.gamma <= 0:
            raise ValueError("gamma must be positive.")

        if config.liquidity_k <= 0:
            raise ValueError("liquidity_k must be positive.")

        if config.horizon <= 0:
            raise ValueError("horizon must be positive.")

        if config.base_half_spread_ticks < 0:
            raise ValueError("base_half_spread_ticks cannot be negative.")

        if config.volatility_multiplier < 0:
            raise ValueError("volatility_multiplier cannot be negative.")

        if config.max_half_spread_ticks <= 0:
            raise ValueError("max_half_spread_ticks must be positive.")

        if config.max_inventory <= 0:
            raise ValueError("max_inventory must be positive.")

        if config.inventory_skew_ticks_per_unit < 0:
            raise ValueError("inventory_skew_ticks_per_unit cannot be negative.")

        if config.max_inventory_skew_ticks < 0:
            raise ValueError("max_inventory_skew_ticks cannot be negative.")

        if config.max_imbalance_shift_ticks < 0:
            raise ValueError("max_imbalance_shift_ticks cannot be negative.")

        if config.base_quote_size <= 0:
            raise ValueError("base_quote_size must be positive.")

        if config.max_quote_size <= 0:
            raise ValueError("max_quote_size must be positive.")

    @staticmethod
    def _clamp(value: float, lower: float, upper: float) -> float:
        return max(lower, min(value, upper))

    def calculate_quote(
        self,
        mid_price: float,
        inventory: int,
        volatility: float,
        book_imbalance: float = 0.0,
        trade_imbalance: float = 0.0,
        best_bid: int | None = None,
        best_ask: int | None = None,
    ) -> Quote:
        if not math.isfinite(mid_price) or mid_price <= 0:
            raise ValueError("mid_price must be a positive finite number.")

        if not math.isfinite(volatility) or volatility < 0:
            raise ValueError("volatility must be a non-negative finite number.")

        if not math.isfinite(book_imbalance):
            raise ValueError("book_imbalance must be finite.")

        if not math.isfinite(trade_imbalance):
            raise ValueError("trade_imbalance must be finite.")

        if not isinstance(inventory, int):
            raise ValueError("inventory must be an integer.")

        if abs(inventory) > self.config.max_inventory:
            raise ValueError("inventory exceeds the configured maximum.")

        if best_bid is not None and best_bid <= 0:
            raise ValueError("best_bid must be positive.")

        if best_ask is not None and best_ask <= 0:
            raise ValueError("best_ask must be positive.")

        if best_bid is not None and best_ask is not None:
            if best_bid >= best_ask:
                raise ValueError("best_bid must be lower than best_ask.")

        config = self.config

        inventory_ratio = self._clamp(
            inventory / config.max_inventory,
            -1.0,
            1.0,
        )

        # Increase the price adjustment as inventory approaches its limit.
        inventory_skew = (
            -inventory_ratio * config.max_inventory_skew_ticks
        )

        # Combine order-book and trade-flow signals.
        flow_signal = self._clamp(
            (book_imbalance + trade_imbalance) / 2.0,
            -1.0,
            1.0,
        )

        flow_shift = (
            flow_signal * config.max_imbalance_shift_ticks
        )

        reservation_price = (
            mid_price + inventory_skew + flow_shift
        )

        # Volatility-dependent spread protection.
        sigma_price = mid_price * volatility

        volatility_risk = (
            0.5
            * config.gamma
            * (sigma_price ** 2)
            * config.horizon
        )

        volatility_buffer = (
            config.volatility_multiplier * sigma_price
        )

        # Liquidity-sensitive spread component.
        avellaneda_component = (
            math.log1p(config.gamma / config.liquidity_k)
            / config.gamma
        )

        raw_half_spread = (
            config.base_half_spread_ticks
            + avellaneda_component
            + volatility_risk
            + volatility_buffer
        )

        half_spread = self._clamp(
            raw_half_spread,
            1.0,
            config.max_half_spread_ticks,
        )

        bid_price = math.floor(
            reservation_price - half_spread
        )

        ask_price = math.ceil(
            reservation_price + half_spread
        )

        # Keep quotes passive relative to the current order book.
        if best_ask is not None:
            bid_price = min(bid_price, best_ask - 1)

        if best_bid is not None:
            ask_price = max(ask_price, best_bid + 1)

        # Inventory-aware sizing:
        # Long inventory reduces buying and increases selling.
        # Short inventory reduces selling and increases buying.
        bid_size_factor = max(0.0, 1.0 - inventory_ratio)
        ask_size_factor = max(0.0, 1.0 + inventory_ratio)

        bid_size = min(
            config.max_quote_size,
            int(round(config.base_quote_size * bid_size_factor)),
        )

        ask_size = min(
            config.max_quote_size,
            int(round(config.base_quote_size * ask_size_factor)),
        )

        # Do not quote a side that would increase an already-maximal position.
        if inventory >= config.max_inventory:
            bid_size = 0

        if inventory <= -config.max_inventory:
            ask_size = 0

        return Quote(
            bid_price=max(1, bid_price),
            ask_price=max(1, ask_price),
            bid_size=bid_size,
            ask_size=ask_size,
            reservation_price=reservation_price,
            half_spread=half_spread,
        )

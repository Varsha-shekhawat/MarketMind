
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class PricingConfig:
    gamma: float = 0.01
    liquidity_k: float = 1.5
    horizon: float = 1.0
    base_half_spread_ticks: float = 1.0
    volatility_multiplier: float = 1.0
    max_half_spread_ticks: float = 100.0
    max_inventory: int = 100
    inventory_skew_ticks_per_unit: float = 0.5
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
    """Explainable Avellaneda–Stoikov-inspired quote pricing model.

    Volatility is measured as the standard deviation of fractional
    mid-price returns. Prices and quote widths are expressed in ticks.
    """

    def __init__(self, config: PricingConfig | None = None) -> None:
        self.config = config or PricingConfig()
        self._validate_config()

    def _validate_config(self) -> None:
        c = self.config

        positive_values = {
            "gamma": c.gamma,
            "liquidity_k": c.liquidity_k,
            "horizon": c.horizon,
            "base_half_spread_ticks": c.base_half_spread_ticks,
            "max_half_spread_ticks": c.max_half_spread_ticks,
            "inventory_skew_ticks_per_unit": c.inventory_skew_ticks_per_unit,
        }

        for name, value in positive_values.items():
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be positive and finite.")

        nonnegative_values = {
            "volatility_multiplier": c.volatility_multiplier,
            "max_imbalance_shift_ticks": c.max_imbalance_shift_ticks,
        }

        for name, value in nonnegative_values.items():
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be non-negative and finite.")

        if c.max_inventory <= 0:
            raise ValueError("max_inventory must be positive.")
        if c.base_quote_size <= 0 or c.max_quote_size < c.base_quote_size:
            raise ValueError("Invalid quote size configuration.")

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
        c = self.config

        if not math.isfinite(mid_price) or mid_price <= 0:
            raise ValueError("Mid-price must be positive and finite.")
        if isinstance(inventory, bool) or not isinstance(inventory, int):
            raise ValueError("Inventory must be an integer.")
        if abs(inventory) > c.max_inventory:
            raise ValueError("Inventory exceeds configured hard limit.")
        if not math.isfinite(volatility) or volatility < 0:
            raise ValueError("Volatility must be finite and non-negative.")
        if not -1 <= book_imbalance <= 1:
            raise ValueError("Book imbalance must be between -1 and 1.")
        if not -1 <= trade_imbalance <= 1:
            raise ValueError("Trade imbalance must be between -1 and 1.")

        if best_bid is not None and best_bid <= 0:
            raise ValueError("Best bid must be positive.")
        if best_ask is not None and best_ask <= 0:
            raise ValueError("Best ask must be positive.")
        if (
            best_bid is not None
            and best_ask is not None
            and best_bid >= best_ask
        ):
            raise ValueError("Reference order book must not be crossed.")

        sigma_price = mid_price * volatility

        # Inventory moves the reservation price away from the market mid.
        inventory_risk = (
            c.gamma * sigma_price**2 * c.horizon
        )
        reservation = mid_price - inventory * inventory_risk

        # Order-flow imbalance shifts the reservation price toward the
        # side experiencing stronger buying or selling pressure.
        flow_signal = (book_imbalance + trade_imbalance) / 2
        flow_shift = (
            flow_signal * c.max_imbalance_shift_ticks
        )
        reservation += flow_shift

        # Simplified A-S-inspired risk premium plus a volatility buffer.
        avellaneda_half_spread = (
            0.5 * c.gamma * sigma_price**2 * c.horizon
            + math.log1p(c.gamma / c.liquidity_k) / c.gamma
        )

        volatility_buffer = (
            c.volatility_multiplier * sigma_price
        )

        half_spread = (
            c.base_half_spread_ticks
            + avellaneda_half_spread
            + volatility_buffer
        )
        half_spread = min(half_spread, c.max_half_spread_ticks)

        bid = max(1, math.floor(reservation - half_spread))
        ask = max(bid + 1, math.ceil(reservation + half_spread))

        # Keep quotes passive relative to the current opposing best price.
        if best_ask is not None:
            bid = min(bid, best_ask - 1)
        if best_bid is not None:
            ask = max(ask, best_bid + 1)

        # Inventory-aware size skew: reduce buying when long and
        # reduce selling when short.
        inventory_ratio = inventory / c.max_inventory

        bid_factor = max(0.0, 1.0 - inventory_ratio)
        ask_factor = max(0.0, 1.0 + inventory_ratio)

        bid_size = min(
            c.max_quote_size,
            math.floor(c.base_quote_size * bid_factor),
        )
        ask_size = min(
            c.max_quote_size,
            math.floor(c.base_quote_size * ask_factor),
        )

        # Hard inventory boundary: never quote in the direction
        # that would increase an already-maximal position.
        if inventory >= c.max_inventory:
            bid_size = 0
        if inventory <= -c.max_inventory:
            ask_size = 0

        return Quote(
            bid_price=bid,
            ask_price=ask,
            bid_size=bid_size,
            ask_size=ask_size,
            reservation_price=reservation,
            half_spread=half_spread,
        )

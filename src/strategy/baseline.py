
from __future__ import annotations

import math

from src.strategy.pricing import Quote
from src.market.market_data import MarketObservation


class FixedSpreadMarketMaker:
    """Baseline that quotes a constant spread and constant size."""

    def __init__(
        self,
        half_spread_ticks: int = 3,
        quote_size: int = 10,
    ) -> None:
        if (
            isinstance(half_spread_ticks, bool)
            or not isinstance(half_spread_ticks, int)
            or half_spread_ticks <= 0
        ):
            raise ValueError("Half-spread must be a positive integer.")

        if (
            isinstance(quote_size, bool)
            or not isinstance(quote_size, int)
            or quote_size <= 0
        ):
            raise ValueError("Quote size must be a positive integer.")

        self.half_spread_ticks = half_spread_ticks
        self.quote_size = quote_size

    def generate_quote(
        self,
        observation: MarketObservation,
        inventory: int,
        best_bid: int | None = None,
        best_ask: int | None = None,
    ) -> Quote:
        if observation.mid_price is None:
            raise ValueError("Cannot quote without a market mid-price.")

        mid = observation.mid_price
        if not math.isfinite(mid) or mid <= 0:
            raise ValueError("Mid-price must be positive and finite.")

        bid = max(1, math.floor(mid - self.half_spread_ticks))
        ask = max(bid + 1, math.ceil(mid + self.half_spread_ticks))

        if best_ask is not None:
            bid = min(bid, best_ask - 1)
        if best_bid is not None:
            ask = max(ask, best_bid + 1)

        return Quote(
            bid_price=bid,
            ask_price=ask,
            bid_size=self.quote_size,
            ask_size=self.quote_size,
            reservation_price=mid,
            half_spread=float(self.half_spread_ticks),
        )


class InventoryAwareMarketMaker:
    """Baseline that skews prices and sizes using inventory only."""

    def __init__(
        self,
        half_spread_ticks: int = 3,
        quote_size: int = 10,
        max_inventory: int = 100,
        inventory_skew_ticks: float = 3.0,
    ) -> None:
        if (
            isinstance(half_spread_ticks, bool)
            or not isinstance(half_spread_ticks, int)
            or half_spread_ticks <= 0
        ):
            raise ValueError("Half-spread must be a positive integer.")

        if (
            isinstance(quote_size, bool)
            or not isinstance(quote_size, int)
            or quote_size <= 0
        ):
            raise ValueError("Quote size must be a positive integer.")

        if (
            isinstance(max_inventory, bool)
            or not isinstance(max_inventory, int)
            or max_inventory <= 0
        ):
            raise ValueError("Maximum inventory must be positive.")

        if not math.isfinite(inventory_skew_ticks) or inventory_skew_ticks < 0:
            raise ValueError("Inventory skew must be finite and non-negative.")

        self.half_spread_ticks = half_spread_ticks
        self.quote_size = quote_size
        self.max_inventory = max_inventory
        self.inventory_skew_ticks = inventory_skew_ticks

    def generate_quote(
        self,
        observation: MarketObservation,
        inventory: int,
        best_bid: int | None = None,
        best_ask: int | None = None,
    ) -> Quote:
        if observation.mid_price is None:
            raise ValueError("Cannot quote without a market mid-price.")

        mid = observation.mid_price
        if not math.isfinite(mid) or mid <= 0:
            raise ValueError("Mid-price must be positive and finite.")

        if isinstance(inventory, bool) or not isinstance(inventory, int):
            raise ValueError("Inventory must be an integer.")

        if abs(inventory) > self.max_inventory:
            raise ValueError("Inventory exceeds configured hard limit.")

        inventory_ratio = inventory / self.max_inventory
        reservation = mid - inventory_ratio * self.inventory_skew_ticks

        bid = max(
            1, math.floor(reservation - self.half_spread_ticks)
        )
        ask = max(
            bid + 1, math.ceil(reservation + self.half_spread_ticks)
        )

        if best_ask is not None:
            bid = min(bid, best_ask - 1)
        if best_bid is not None:
            ask = max(ask, best_bid + 1)

        bid_size = math.floor(
            self.quote_size * max(0.0, 1.0 - inventory_ratio)
        )
        ask_size = math.floor(
            self.quote_size * max(0.0, 1.0 + inventory_ratio)
        )

        if inventory >= self.max_inventory:
            bid_size = 0
        if inventory <= -self.max_inventory:
            ask_size = 0

        return Quote(
            bid_price=bid,
            ask_price=ask,
            bid_size=bid_size,
            ask_size=ask_size,
            reservation_price=reservation,
            half_spread=float(self.half_spread_ticks),
        )

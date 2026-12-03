
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class MarketObservation:
    mid_price: float | None
    spread: float | None
    order_book_imbalance: float
    trade_imbalance: float
    volatility: float
    price_change: float
    activity: int
    bid_depth: int
    ask_depth: int


class MarketDataProcessor:
    """Calculates rolling market signals from exchange snapshots."""

    def __init__(self, window: int = 20) -> None:
        if isinstance(window, bool) or not isinstance(window, int) or window < 2:
            raise ValueError("Window must be an integer of at least 2.")

        self.window = window
        self.mid_prices: deque[float] = deque(maxlen=window + 1)
        self.returns: deque[float] = deque(maxlen=window)
        self.trade_flows: deque[tuple[float, float]] = deque(maxlen=window)
        self.activity = 0
        self.latest: MarketObservation | None = None

    def update(
        self,
        snapshot: dict,
        signed_trade_volume: float = 0.0,
        total_trade_volume: float = 0.0,
    ) -> MarketObservation:
        """Process one snapshot.

        signed_trade_volume is positive for buyer-initiated trades and
        negative for seller-initiated trades.
        """

        self._validate_volume(signed_trade_volume, total_trade_volume)

        bid = snapshot.get("best_bid")
        ask = snapshot.get("best_ask")
        mid = snapshot.get("mid_price")

        if mid is not None:
            if not isinstance(mid, (int, float)) or not math.isfinite(mid) or mid <= 0:
                raise ValueError("Mid-price must be a positive finite number.")
            if bid is not None and ask is not None and bid >= ask:
                raise ValueError("Best bid must be below best ask.")
            self.mid_prices.append(float(mid))

            if len(self.mid_prices) >= 2:
                previous = self.mid_prices[-2]
                change = (self.mid_prices[-1] - previous) / previous
                self.returns.append(change)
            else:
                change = 0.0
        else:
            change = 0.0

        bids = snapshot.get("bids", [])
        asks = snapshot.get("asks", [])
        bid_depth = self._total_depth(bids)
        ask_depth = self._total_depth(asks)
        total_depth = bid_depth + ask_depth

        book_imbalance = (
            (bid_depth - ask_depth) / total_depth
            if total_depth > 0 else 0.0
        )

        self.trade_flows.append(
            (float(signed_trade_volume), float(total_trade_volume))
        )
        signed_sum = sum(item[0] for item in self.trade_flows)
        total_sum = sum(item[1] for item in self.trade_flows)

        trade_imbalance = (
            signed_sum / total_sum if total_sum > 0 else 0.0
        )

        volatility = (
            self._standard_deviation(self.returns)
            if len(self.returns) >= 2 else 0.0
        )

        spread = (
            float(ask - bid)
            if bid is not None and ask is not None else None
        )

        self.activity += 1

        self.latest = MarketObservation(
            mid_price=float(mid) if mid is not None else None,
            spread=spread,
            order_book_imbalance=book_imbalance,
            trade_imbalance=trade_imbalance,
            volatility=volatility,
            price_change=change,
            activity=self.activity,
            bid_depth=bid_depth,
            ask_depth=ask_depth,
        )
        return self.latest

    @staticmethod
    def _validate_volume(signed: float, total: float) -> None:
        if not math.isfinite(signed) or not math.isfinite(total):
            raise ValueError("Trade volumes must be finite.")
        if total < 0 or abs(signed) > total:
            raise ValueError("Invalid signed or total trade volume.")

    @staticmethod
    def _total_depth(levels: list | tuple) -> int:
        total = 0
        for level in levels:
            if len(level) != 2:
                raise ValueError("Each depth level must contain price and quantity.")
            price, quantity = level
            if (
                isinstance(quantity, bool)
                or not isinstance(quantity, int)
                or quantity < 0
                or price <= 0
            ):
                raise ValueError("Invalid order-book depth level.")
            total += quantity
        return total

    @staticmethod
    def _standard_deviation(values: deque[float]) -> float:
        if len(values) < 2:
            return 0.0
        mean = sum(values) / len(values)
        variance = sum((value - mean) ** 2 for value in values) / len(values)
        return math.sqrt(variance)

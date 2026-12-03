
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from src.market.order_book import LimitOrderBook, Side, Trade


@dataclass(frozen=True)
class ExchangeConfig:
    initial_price: int = 10_000
    volatility: float = 0.001
    liquidity_levels: int = 5
    base_quantity: int = 20
    tick_size: int = 1
    jump_probability: float = 0.01
    jump_scale: float = 0.01


class SimulatedExchange:
    """Seeded exchange simulator with stochastic prices and external liquidity."""

    def __init__(
        self,
        config: ExchangeConfig | None = None,
        seed: int = 42,
    ) -> None:
        self.config = config or ExchangeConfig()
        self._validate_config()

        self.rng = random.Random(seed)
        self.seed = seed
        self.book = LimitOrderBook()
        self.reference_price = float(self.config.initial_price)
        self.tick = 0
        self.external_order_ids: list[str] = []
        self.market_trades: list[Trade] = []

        self.refresh_liquidity()

    def _validate_config(self) -> None:
        c = self.config

        if c.initial_price <= 0:
            raise ValueError("Initial price must be positive.")
        if not math.isfinite(c.volatility) or c.volatility < 0:
            raise ValueError("Volatility must be finite and non-negative.")
        if c.liquidity_levels <= 0:
            raise ValueError("Liquidity levels must be positive.")
        if c.base_quantity <= 0:
            raise ValueError("Base quantity must be positive.")
        if c.tick_size <= 0:
            raise ValueError("Tick size must be positive.")
        if not 0 <= c.jump_probability <= 1:
            raise ValueError("Jump probability must be between 0 and 1.")
        if not math.isfinite(c.jump_scale) or c.jump_scale < 0:
            raise ValueError("Jump scale must be finite and non-negative.")

    @property
    def mid_price(self) -> float:
        return self.reference_price

    def advance_market(self) -> float:
        """Advance the reference price by one seeded stochastic time step."""

        self.tick += 1
        shock = self.rng.gauss(0, self.config.volatility)

        if self.rng.random() < self.config.jump_probability:
            direction = self.rng.choice((-1, 1))
            shock += direction * self.rng.uniform(
                0, self.config.jump_scale
            )

        self.reference_price *= math.exp(shock)
        self.reference_price = max(
            float(self.config.tick_size), self.reference_price
        )

        self.refresh_liquidity()
        return self.reference_price

    def refresh_liquidity(self) -> None:
        """Replace the simulator's previous external quotes."""

        for order_id in self.external_order_ids:
            self.book.cancel_order(order_id)

        self.external_order_ids.clear()

        center = max(
            self.config.tick_size,
            round(self.reference_price / self.config.tick_size)
            * self.config.tick_size,
        )

        for level in range(1, self.config.liquidity_levels + 1):
            offset = level * self.config.tick_size
            bid = center - offset
            ask = center + offset

            if bid > 0:
                bid_id = f"EXT-B-{self.tick}-{level}"
                self.book.submit_order(
                    bid_id,
                    Side.BUY,
                    bid,
                    self._liquidity_quantity(),
                )
                self.external_order_ids.append(bid_id)

            ask_id = f"EXT-S-{self.tick}-{level}"
            self.book.submit_order(
                ask_id,
                Side.SELL,
                ask,
                self._liquidity_quantity(),
            )
            self.external_order_ids.append(ask_id)

    def _liquidity_quantity(self) -> int:
        """Generate modest, seeded variations in displayed depth."""

        variation = self.rng.randint(0, self.config.base_quantity // 2)
        return self.config.base_quantity + variation

    def submit_market_order(
        self,
        order_id: str,
        side: Side | str,
        quantity: int,
    ) -> tuple[list[Trade], int]:
        trades, remaining = self.book.submit_market_order(
            order_id, side, quantity
        )
        self.market_trades.extend(trades)
        return trades, remaining

    def snapshot(self) -> dict:
        """Return a serializable snapshot of the current exchange state."""

        depth = self.book.get_depth(self.config.liquidity_levels)

        return {
            "tick": self.tick,
            "reference_price": self.reference_price,
            "best_bid": self.book.best_bid,
            "best_ask": self.book.best_ask,
            "mid_price": self.book.mid_price,
            "bids": depth["bids"],
            "asks": depth["asks"],
            "trade_count": len(self.market_trades),
        }


from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from enum import Enum
from typing import Deque


class Side(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderStatus(str, Enum):
    OPEN = "OPEN"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"


@dataclass
class Order:
    order_id: str
    side: Side
    price: int
    quantity: int
    remaining: int
    timestamp: int
    status: OrderStatus = OrderStatus.OPEN


@dataclass(frozen=True)
class Trade:
    trade_id: int
    buy_order_id: str
    sell_order_id: str
    price: int
    quantity: int
    timestamp: int


class LimitOrderBook:
    """Price-time-priority order book using integer price ticks."""

    def __init__(self) -> None:
        self.bids: dict[int, Deque[Order]] = defaultdict(deque)
        self.asks: dict[int, Deque[Order]] = defaultdict(deque)
        self.active_orders: dict[str, Order] = {}
        self.used_order_ids: set[str] = set()
        self.trades: list[Trade] = []
        self._next_timestamp = 0
        self._next_trade_id = 1

    def submit_order(
        self, order_id: str, side: Side | str, price: int, quantity: int
    ) -> list[Trade]:
        if not isinstance(order_id, str) or not order_id.strip():
            raise ValueError("Order ID must be a non-empty string.")
        if order_id in self.used_order_ids:
            raise ValueError(f"Order ID already used: {order_id}")

        try:
            side = Side(side.upper())
        except (ValueError, AttributeError):
            raise ValueError("Side must be BUY or SELL.") from None

        if isinstance(price, bool) or not isinstance(price, int) or price <= 0:
            raise ValueError("Price must be a positive integer tick.")
        if (
            isinstance(quantity, bool)
            or not isinstance(quantity, int)
            or quantity <= 0
        ):
            raise ValueError("Quantity must be a positive integer.")

        self.used_order_ids.add(order_id)
        self._next_timestamp += 1

        incoming = Order(
            order_id, side, price, quantity, quantity, self._next_timestamp
        )
        new_trades: list[Trade] = []

        while incoming.remaining > 0:
            resting = self._best_opposing_order(side)
            if resting is None:
                break

            crosses = (
                price >= resting.price
                if side == Side.BUY
                else price <= resting.price
            )
            if not crosses:
                break

            fill_qty = min(incoming.remaining, resting.remaining)

            trade = Trade(
                trade_id=self._next_trade_id,
                buy_order_id=(
                    incoming.order_id if side == Side.BUY else resting.order_id
                ),
                sell_order_id=(
                    resting.order_id if side == Side.BUY else incoming.order_id
                ),
                price=resting.price,
                quantity=fill_qty,
                timestamp=self._next_timestamp,
            )
            self._next_trade_id += 1
            self.trades.append(trade)
            new_trades.append(trade)

            incoming.remaining -= fill_qty
            resting.remaining -= fill_qty

            if resting.remaining == 0:
                resting.status = OrderStatus.FILLED
                self.active_orders.pop(resting.order_id, None)
            else:
                resting.status = OrderStatus.PARTIALLY_FILLED

            self._remove_empty_levels()

        if incoming.remaining == 0:
            incoming.status = OrderStatus.FILLED
        else:
            if incoming.remaining < incoming.quantity:
                incoming.status = OrderStatus.PARTIALLY_FILLED

            self.active_orders[incoming.order_id] = incoming
            book = self.bids if side == Side.BUY else self.asks
            book[price].append(incoming)

        return new_trades

    
    def submit_market_order(
        self, order_id: str, side: Side | str, quantity: int
    ) -> tuple[list[Trade], int]:
        """Execute against available opposing liquidity without resting.

        Returns the generated trades and any unfilled quantity.
        """
        if not isinstance(order_id, str) or not order_id.strip():
            raise ValueError("Order ID must be a non-empty string.")
        if order_id in self.used_order_ids:
            raise ValueError(f"Order ID already used: {order_id}")

        try:
            side = Side(side.upper())
        except (ValueError, AttributeError):
            raise ValueError("Side must be BUY or SELL.") from None

        if (
            isinstance(quantity, bool)
            or not isinstance(quantity, int)
            or quantity <= 0
        ):
            raise ValueError("Quantity must be a positive integer.")

        self.used_order_ids.add(order_id)
        self._next_timestamp += 1
        remaining = quantity
        new_trades: list[Trade] = []

        while remaining > 0:
            resting = self._best_opposing_order(side)
            if resting is None:
                break

            fill_qty = min(remaining, resting.remaining)
            trade = Trade(
                trade_id=self._next_trade_id,
                buy_order_id=(
                    order_id if side == Side.BUY else resting.order_id
                ),
                sell_order_id=(
                    resting.order_id if side == Side.BUY else order_id
                ),
                price=resting.price,
                quantity=fill_qty,
                timestamp=self._next_timestamp,
            )

            self._next_trade_id += 1
            self.trades.append(trade)
            new_trades.append(trade)

            remaining -= fill_qty
            resting.remaining -= fill_qty

            if resting.remaining == 0:
                resting.status = OrderStatus.FILLED
                self.active_orders.pop(resting.order_id, None)
            else:
                resting.status = OrderStatus.PARTIALLY_FILLED

            self._remove_empty_levels()

        return new_trades, remaining


    def cancel_order(self, order_id: str) -> bool:
        order = self.active_orders.pop(order_id, None)
        if order is None:
            return False

        order.status = OrderStatus.CANCELLED
        self._remove_empty_levels()
        return True

    def _is_active(self, order: Order) -> bool:
        return (
            self.active_orders.get(order.order_id) is order
            and order.remaining > 0
        )

    def _best_opposing_order(self, incoming_side: Side) -> Order | None:
        book = self.asks if incoming_side == Side.BUY else self.bids

        while book:
            valid_prices = [
                price for price, queue in book.items()
                if any(self._is_active(order) for order in queue)
            ]
            if not valid_prices:
                return None

            best_price = (
                min(valid_prices) if incoming_side == Side.BUY
                else max(valid_prices)
            )
            queue = book[best_price]

            while queue and not self._is_active(queue[0]):
                queue.popleft()

            if queue:
                return queue[0]

            del book[best_price]

        return None

    def _remove_empty_levels(self) -> None:
        for book in (self.bids, self.asks):
            empty = [
                price for price, queue in book.items()
                if not any(self._is_active(order) for order in queue)
            ]
            for price in empty:
                del book[price]

    @property
    def best_bid(self) -> int | None:
        prices = [
            price for price, queue in self.bids.items()
            if any(self._is_active(order) for order in queue)
        ]
        return max(prices) if prices else None

    @property
    def best_ask(self) -> int | None:
        prices = [
            price for price, queue in self.asks.items()
            if any(self._is_active(order) for order in queue)
        ]
        return min(prices) if prices else None

    @property
    def mid_price(self) -> float | None:
        if self.best_bid is None or self.best_ask is None:
            return None
        return (self.best_bid + self.best_ask) / 2

    def get_depth(self, levels: int = 5) -> dict[str, list[tuple[int, int]]]:
        if isinstance(levels, bool) or not isinstance(levels, int) or levels <= 0:
            raise ValueError("Levels must be a positive integer.")

        bids = []
        asks = []

        for price in sorted(self.bids, reverse=True):
            qty = sum(
                order.remaining for order in self.bids[price]
                if self._is_active(order)
            )
            if qty:
                bids.append((price, qty))

        for price in sorted(self.asks):
            qty = sum(
                order.remaining for order in self.asks[price]
                if self._is_active(order)
            )
            if qty:
                asks.append((price, qty))

        return {"bids": bids[:levels], "asks": asks[:levels]}

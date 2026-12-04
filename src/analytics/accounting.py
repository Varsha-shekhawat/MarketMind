
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class FillRecord:
    trade_id: int
    side: str
    price: int
    quantity: int
    notional: float
    fee: float


class AccountingLedger:
    """Tracks cash, signed inventory, average cost, fees and trading P&L."""

    def __init__(
        self,
        initial_cash: float = 100_000.0,
        fee_rate_bps: float = 1.0,
    ) -> None:
        if not math.isfinite(initial_cash) or initial_cash <= 0:
            raise ValueError("Initial cash must be positive and finite.")
        if not math.isfinite(fee_rate_bps) or fee_rate_bps < 0:
            raise ValueError("Fee rate must be finite and non-negative.")

        self.initial_cash = float(initial_cash)
        self.cash = float(initial_cash)
        self.fee_rate_bps = fee_rate_bps

        self.inventory = 0
        self.average_cost = 0.0
        self.realized_pnl = 0.0
        self.fees_paid = 0.0

        self.fills: list[FillRecord] = []
        self.processed_trade_ids: set[int] = set()
        self.equity_curve: list[float] = [float(initial_cash)]

    def record_fill(
        self,
        trade_id: int,
        side: str,
        price: int,
        quantity: int,
    ) -> FillRecord:
        """Apply a unique execution using weighted-average cost accounting."""

        if isinstance(trade_id, bool) or not isinstance(trade_id, int) or trade_id <= 0:
            raise ValueError("Trade ID must be a positive integer.")
        if trade_id in self.processed_trade_ids:
            raise ValueError(f"Trade {trade_id} has already been processed.")
        if side not in {"BUY", "SELL"}:
            raise ValueError("Side must be BUY or SELL.")
        if isinstance(price, bool) or not isinstance(price, int) or price <= 0:
            raise ValueError("Price must be a positive integer.")
        if (
            isinstance(quantity, bool)
            or not isinstance(quantity, int)
            or quantity <= 0
        ):
            raise ValueError("Quantity must be a positive integer.")

        notional = float(price * quantity)
        fee = notional * self.fee_rate_bps / 10_000.0

        if side == "BUY":
            self._apply_buy(price, quantity)
            self.cash -= notional + fee
        else:
            self._apply_sell(price, quantity)
            self.cash += notional - fee

        self.fees_paid += fee
        self.processed_trade_ids.add(trade_id)

        fill = FillRecord(
            trade_id=trade_id,
            side=side,
            price=price,
            quantity=quantity,
            notional=notional,
            fee=fee,
        )
        self.fills.append(fill)
        return fill

    def _apply_buy(self, price: int, quantity: int) -> None:
        old_position = self.inventory

        if old_position >= 0:
            new_position = old_position + quantity
            self.average_cost = (
                (old_position * self.average_cost + quantity * price)
                / new_position
            )
            self.inventory = new_position
            return

        short_to_cover = min(quantity, abs(old_position))
        self.realized_pnl += (
            self.average_cost - price
        ) * short_to_cover

        new_position = old_position + quantity

        if new_position < 0:
            self.inventory = new_position
        elif new_position == 0:
            self.inventory = 0
            self.average_cost = 0.0
        else:
            self.inventory = new_position
            self.average_cost = float(price)

    def _apply_sell(self, price: int, quantity: int) -> None:
        old_position = self.inventory

        if old_position <= 0:
            old_short_size = abs(old_position)
            new_short_size = old_short_size + quantity
            self.average_cost = (
                (old_short_size * self.average_cost + quantity * price)
                / new_short_size
            )
            self.inventory = -new_short_size
            return

        long_to_close = min(quantity, old_position)
        self.realized_pnl += (
            price - self.average_cost
        ) * long_to_close

        new_position = old_position - quantity

        if new_position > 0:
            self.inventory = new_position
        elif new_position == 0:
            self.inventory = 0
            self.average_cost = 0.0
        else:
            self.inventory = new_position
            self.average_cost = float(price)

    def unrealized_pnl(self, mid_price: float) -> float:
        self._validate_mid(mid_price)

        if self.inventory > 0:
            return (mid_price - self.average_cost) * self.inventory
        if self.inventory < 0:
            return (self.average_cost - mid_price) * abs(self.inventory)
        return 0.0

    def marked_equity(self, mid_price: float) -> float:
        self._validate_mid(mid_price)
        return self.cash + self.inventory * mid_price

    def net_pnl(self, mid_price: float) -> float:
        return self.marked_equity(mid_price) - self.initial_cash

    def net_realized_pnl(self) -> float:
        return self.realized_pnl - self.fees_paid

    def record_equity(self, mid_price: float) -> float:
        equity = self.marked_equity(mid_price)
        self.equity_curve.append(equity)
        return equity

    @staticmethod
    def _validate_mid(mid_price: float) -> None:
        if not math.isfinite(mid_price) or mid_price <= 0:
            raise ValueError("Mid-price must be positive and finite.")

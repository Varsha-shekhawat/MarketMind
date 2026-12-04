
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class InventoryTracker:
    """Tracks position, cash, and marked exposure."""

    initial_cash: float = 100_000.0
    inventory: int = 0
    cash: float | None = None

    def __post_init__(self) -> None:
        if self.initial_cash <= 0:
            raise ValueError("Initial cash must be positive.")
        if self.cash is None:
            self.cash = float(self.initial_cash)

    def apply_fill(self, side: str, price: int, quantity: int) -> None:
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

        if side == "BUY":
            self.cash -= price * quantity
            self.inventory += quantity
        else:
            self.cash += price * quantity
            self.inventory -= quantity

    def marked_equity(self, mid_price: float) -> float:
        if mid_price <= 0:
            raise ValueError("Mid-price must be positive.")
        return float(self.cash) + self.inventory * mid_price

    def market_value(self, mid_price: float) -> float:
        if mid_price <= 0:
            raise ValueError("Mid-price must be positive.")
        return abs(self.inventory * mid_price)

    def reset(self) -> None:
        self.inventory = 0
        self.cash = float(self.initial_cash)

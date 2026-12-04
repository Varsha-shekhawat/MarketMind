
from __future__ import annotations

from dataclasses import dataclass

from src.analytics.accounting import AccountingLedger, FillRecord
from src.market.order_book import Side
from src.market.simulator import SimulatedExchange
from src.risk.inventory import InventoryTracker
from src.risk.risk_manager import RiskDecision, RiskManager
from src.risk.toxicity import ToxicityResult
from src.strategy.pricing import Quote


@dataclass(frozen=True)
class ExecutionSummary:
    processed_trades: int
    new_fills: tuple[FillRecord, ...]
    inventory: int
    cash: float
    realized_pnl: float
    fees_paid: float
    risk_decision: RiskDecision | None = None


class ExecutionEngine:
    """Risk-gated execution and accounting for a market-making agent."""

    def __init__(
        self,
        exchange: SimulatedExchange,
        initial_cash: float = 100_000.0,
        fee_rate_bps: float = 1.0,
        risk_manager: RiskManager | None = None,
    ) -> None:
        if initial_cash <= 0:
            raise ValueError("Initial cash must be positive.")

        if fee_rate_bps < 0:
            raise ValueError("Fee rate cannot be negative.")

        self.exchange = exchange
        self.fee_rate_bps = float(fee_rate_bps)

        self.ledger = AccountingLedger(initial_cash, fee_rate_bps)
        self.inventory_tracker = InventoryTracker(initial_cash=initial_cash)
        self.risk_manager = risk_manager or RiskManager()

        self.own_order_ids: set[str] = set()
        self.active_quote_order_ids: set[str] = set()
        self.processed_trade_ids: set[int] = set()
        self._order_counter = 0

    @property
    def inventory(self) -> int:
        return self.inventory_tracker.inventory

    @property
    def cash(self) -> float:
        return self.ledger.cash

    def cancel_quotes(self) -> int:
        """Cancel every currently active market-maker quote."""

        cancelled = 0

        for order_id in list(self.active_quote_order_ids):
            if self.exchange.book.cancel_order(order_id):
                cancelled += 1

        self.active_quote_order_ids.clear()
        return cancelled

    def place_quotes(
        self,
        quote: Quote,
        mid_price: float | None = None,
        volatility: float = 0.0,
        toxicity: ToxicityResult | None = None,
    ) -> ExecutionSummary:
        """Reconcile pending fills before checking and placing new quotes."""

        self._validate_quote(quote)

        # Exchange activity may have filled our resting orders since
        # the previous call. Update cash and inventory before risk checks.
        pending_execution = self.process_new_trades()
        pending_fills = list(pending_execution.new_fills)

        # Remove old quotes before calculating buying power for replacements.
        self.cancel_quotes()

        effective_mid = (
            float(mid_price)
            if mid_price is not None
            else float(quote.reservation_price)
        )

        if effective_mid <= 0:
            raise ValueError("Mid-price must be positive.")

        if volatility < 0:
            raise ValueError("Volatility cannot be negative.")

        current_equity = self.ledger.marked_equity(effective_mid)
        peak_equity = max(
            self.ledger.equity_curve + [current_equity]
        )
        current_pnl = current_equity - self.ledger.initial_cash

        decision = self.risk_manager.evaluate(
            quote=quote,
            inventory=self.inventory,
            mid_price=effective_mid,
            volatility=volatility,
            current_pnl=current_pnl,
            current_equity=current_equity,
            peak_equity=peak_equity,
            toxicity=toxicity,
            available_cash=self.cash,
            fee_rate_bps=self.fee_rate_bps,
        )

        if not decision.approved or decision.quote is None:
            return self._summary(tuple(pending_fills), decision)

        approved_quote = decision.quote

        if approved_quote.bid_size == 0 and approved_quote.ask_size == 0:
            return self._summary(tuple(pending_fills), decision)

        self._order_counter += 1
        prefix = f"MM-{self._order_counter}"

        if approved_quote.bid_size > 0:
            bid_id = f"{prefix}-BID"

            self.own_order_ids.add(bid_id)
            self.active_quote_order_ids.add(bid_id)

            self.exchange.book.submit_order(
                bid_id,
                Side.BUY,
                approved_quote.bid_price,
                approved_quote.bid_size,
            )

        if approved_quote.ask_size > 0:
            ask_id = f"{prefix}-ASK"

            self.own_order_ids.add(ask_id)
            self.active_quote_order_ids.add(ask_id)

            self.exchange.book.submit_order(
                ask_id,
                Side.SELL,
                approved_quote.ask_price,
                approved_quote.ask_size,
            )

        new_execution = self.process_new_trades()
        pending_fills.extend(new_execution.new_fills)

        return self._summary(tuple(pending_fills), decision)

    def process_new_trades(self) -> ExecutionSummary:
        """Process only new executions involving our own orders."""

        new_fills: list[FillRecord] = []

        for trade in self.exchange.book.trades:
            if trade.trade_id in self.processed_trade_ids:
                continue

            buy_is_ours = trade.buy_order_id in self.own_order_ids
            sell_is_ours = trade.sell_order_id in self.own_order_ids

            if not buy_is_ours and not sell_is_ours:
                continue

            if buy_is_ours and sell_is_ours:
                raise RuntimeError(
                    "Self-trade detected between own orders."
                )

            side = "BUY" if buy_is_ours else "SELL"

            fill = self.ledger.record_fill(
                trade_id=trade.trade_id,
                side=side,
                price=trade.price,
                quantity=trade.quantity,
            )

            self.inventory_tracker.apply_fill(
                side,
                trade.price,
                trade.quantity,
            )

            self.inventory_tracker.cash -= fill.fee

            self.processed_trade_ids.add(trade.trade_id)
            new_fills.append(fill)

            for order_id in (
                trade.buy_order_id,
                trade.sell_order_id,
            ):
                if order_id in self.active_quote_order_ids:
                    if order_id not in self.exchange.book.active_orders:
                        self.active_quote_order_ids.discard(order_id)

        self._verify_accounting()

        return self._summary(tuple(new_fills), None)

    def _verify_accounting(self) -> None:
        if self.inventory_tracker.inventory != self.ledger.inventory:
            raise RuntimeError(
                "Inventory accounting reconciliation failed."
            )

        if abs(self.inventory_tracker.cash - self.ledger.cash) > 1e-7:
            raise RuntimeError(
                "Cash accounting reconciliation failed."
            )

        if self.processed_trade_ids != self.ledger.processed_trade_ids:
            raise RuntimeError(
                "Execution ledger reconciliation failed."
            )

        if self.cash < -1e-7:
            raise RuntimeError(
                "Cash balance became negative."
            )

    def _summary(
        self,
        fills: tuple[FillRecord, ...],
        decision: RiskDecision | None,
    ) -> ExecutionSummary:
        return ExecutionSummary(
            processed_trades=len(fills),
            new_fills=fills,
            inventory=self.inventory,
            cash=self.cash,
            realized_pnl=self.ledger.realized_pnl,
            fees_paid=self.ledger.fees_paid,
            risk_decision=decision,
        )

    def record_equity(self, mid_price: float) -> float:
        equity = self.ledger.record_equity(mid_price)
        self._verify_accounting()
        return equity

    @staticmethod
    def _validate_quote(quote: Quote) -> None:
        if (
            isinstance(quote.bid_price, bool)
            or not isinstance(quote.bid_price, int)
            or quote.bid_price <= 0
        ):
            raise ValueError(
                "Bid price must be a positive integer."
            )

        if (
            isinstance(quote.ask_price, bool)
            or not isinstance(quote.ask_price, int)
            or quote.ask_price <= quote.bid_price
        ):
            raise ValueError(
                "Ask price must be an integer above bid price."
            )

        for size in (quote.bid_size, quote.ask_size):
            if (
                isinstance(size, bool)
                or not isinstance(size, int)
                or size < 0
            ):
                raise ValueError(
                    "Quote sizes must be non-negative integers."
                )

        if quote.bid_size == 0 and quote.ask_size == 0:
            raise ValueError(
                "At least one quote side must have positive size."
            )

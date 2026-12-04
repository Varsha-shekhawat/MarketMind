
import pytest

from src.execution.execution_engine import ExecutionEngine
from src.market.order_book import Side
from src.market.simulator import SimulatedExchange
from src.strategy.pricing import Quote


def test_complete_approved_trading_cycle():
    exchange = SimulatedExchange(seed=42)
    engine = ExecutionEngine(
        exchange,
        initial_cash=100_000,
        fee_rate_bps=0,
    )

    quote = Quote(
        bid_price=10_000,
        ask_price=10_002,
        bid_size=10,
        ask_size=10,
        reservation_price=10_001.0,
        half_spread=1.0,
    )

    # 1. Submit quotes through the independent risk manager.
    result = engine.place_quotes(
        quote,
        mid_price=10_001,
        volatility=0.001,
    )

    assert result.risk_decision is not None
    assert result.risk_decision.approved
    assert len(engine.active_quote_order_ids) == 2

    # 2. An external seller executes against our bid.
    exchange.book.submit_order(
        "CYCLE-SELL-1", Side.SELL, 10_000, 4
    )
    buy_result = engine.process_new_trades()

    assert buy_result.processed_trades == 1
    assert engine.inventory == 4
    assert engine.cash == pytest.approx(60_000)

    
    # 3. Respect price-time priority by consuming older
    # external sell liquidity before reaching our ask.
    external_sell_quantity = sum(
        order.remaining
        for order in exchange.book.active_orders.values()
        if order.side == Side.SELL
        and order.price <= 10_002
        and order.order_id not in engine.own_order_ids
    )

    exchange.book.submit_order(
        "CYCLE-BUY-1",
        Side.BUY,
        10_002,
        external_sell_quantity + 3,
    )

    sell_result = engine.process_new_trades()


    assert sell_result.processed_trades == 1
    assert engine.inventory == 1
    assert engine.cash == pytest.approx(90_006)

    # 4. Verify accounting and mark-to-market equity.
    engine._verify_accounting()

    assert engine.ledger.realized_pnl == pytest.approx(6)
    assert engine.ledger.unrealized_pnl(10_001) == pytest.approx(1)
    assert engine.ledger.net_pnl(10_001) == pytest.approx(7)

    # 5. Reprocessing must not duplicate either execution.
    repeated = engine.process_new_trades()

    assert repeated.processed_trades == 0
    assert engine.inventory == 1
    assert engine.cash == pytest.approx(90_006)

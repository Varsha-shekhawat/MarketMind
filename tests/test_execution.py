
import pytest

from src.execution.execution_engine import ExecutionEngine
from src.market.simulator import SimulatedExchange
from src.market.order_book import Side
from src.strategy.pricing import Quote


@pytest.fixture
def exchange():
    return SimulatedExchange(seed=42)


@pytest.fixture
def maker(exchange):
    return ExecutionEngine(exchange, initial_cash=100_000, fee_rate_bps=0)


def sample_quote(bid=10_000, ask=10_002, bid_size=10, ask_size=10):
    return Quote(
        bid_price=bid,
        ask_price=ask,
        bid_size=bid_size,
        ask_size=ask_size,
        reservation_price=(bid + ask) / 2,
        half_spread=(ask - bid) / 2,
    )


def test_places_two_sided_quotes(maker):
    maker.place_quotes(sample_quote())

    assert len(maker.active_quote_order_ids) == 2
    assert all(
        order_id in maker.exchange.book.active_orders
        for order_id in maker.active_quote_order_ids
    )


def test_market_maker_buy_fill_updates_inventory(maker, exchange):
    maker.place_quotes(sample_quote())

    exchange.book.submit_order("EXTERNAL-SELL", Side.SELL, 10_000, 4)
    summary = maker.process_new_trades()

    assert summary.processed_trades == 1
    assert maker.inventory == 4
    assert maker.cash == 60_000


def test_market_maker_sell_fill_updates_inventory(maker, exchange):
    maker.place_quotes(sample_quote(bid=9_998, ask=10_000))

    exchange.book.submit_order("EXTERNAL-BUY", Side.BUY, 10_000, 3)
    summary = maker.process_new_trades()

    assert summary.processed_trades == 1
    assert maker.inventory == -3
    assert maker.cash == 130_000


def test_partial_fill_is_processed_correctly(maker, exchange):
    maker.place_quotes(sample_quote())

    exchange.book.submit_order("EXTERNAL-SELL", Side.SELL, 10_000, 4)
    maker.process_new_trades()

    remaining = [
        order for order in exchange.book.active_orders.values()
        if order.order_id.endswith("-BID")
    ]

    assert maker.inventory == 4
    assert len(remaining) == 1
    assert remaining[0].remaining == 6


def test_reprocessing_does_not_duplicate_fills(maker, exchange):
    maker.place_quotes(sample_quote())
    exchange.book.submit_order("EXTERNAL-SELL", Side.SELL, 10_000, 4)

    first = maker.process_new_trades()
    second = maker.process_new_trades()

    assert first.processed_trades == 1
    assert second.processed_trades == 0
    assert maker.inventory == 4


def test_replacing_quotes_cancels_old_orders(maker, exchange):
    maker.place_quotes(sample_quote())
    old_ids = set(maker.active_quote_order_ids)

    maker.place_quotes(sample_quote(bid=9_997, ask=10_003))

    assert not old_ids.intersection(exchange.book.active_orders)
    assert len(maker.active_quote_order_ids) == 2


def test_cancel_quotes_removes_active_quotes(maker):
    maker.place_quotes(sample_quote())

    cancelled = maker.cancel_quotes()

    assert cancelled == 2
    assert not maker.active_quote_order_ids


def test_zero_sized_side_is_not_submitted(maker):
    maker.place_quotes(sample_quote(bid_size=0, ask_size=10))

    assert len(maker.active_quote_order_ids) == 1
    assert all("ASK" in order_id for order_id in maker.active_quote_order_ids)


def test_unrelated_trades_do_not_change_market_maker_inventory(maker, exchange):
    exchange.book.submit_order("EXTERNAL-BUY", Side.BUY, 9_000, 5)
    exchange.book.submit_order("EXTERNAL-SELL", Side.SELL, 9_000, 5)

    summary = maker.process_new_trades()

    assert summary.processed_trades == 0
    assert maker.inventory == 0


def test_invalid_quote_is_rejected(maker):
    with pytest.raises(ValueError):
        maker.place_quotes(sample_quote(bid=10_005, ask=10_002))

    with pytest.raises(ValueError):
        maker.place_quotes(sample_quote(bid_size=-1))


def test_accounting_reconciliation_after_fill(maker, exchange):
    maker.place_quotes(sample_quote())

    exchange.book.submit_order("EXTERNAL-SELL", Side.SELL, 10_000, 5)
    maker.process_new_trades()

    assert maker.inventory_tracker.inventory == maker.ledger.inventory
    assert maker.inventory_tracker.cash == pytest.approx(maker.ledger.cash)



def test_fees_are_reconciled_after_execution(exchange):
    maker = ExecutionEngine(exchange, fee_rate_bps=10)
    maker.place_quotes(sample_quote())

    exchange.book.submit_order(
        "EXTERNAL-SELL", Side.SELL, 10_000, 5
    )
    maker.process_new_trades()

    # 10 bps on 50,000 notional = 50 fee.
    assert maker.ledger.fees_paid == pytest.approx(50)
    assert maker.inventory_tracker.cash == pytest.approx(maker.ledger.cash)


def test_execution_engine_records_equity(maker):
    equity = maker.record_equity(10_000)

    assert equity == 100_000
    assert len(maker.ledger.equity_curve) == 2

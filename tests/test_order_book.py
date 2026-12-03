
import pytest

from src.market.order_book import (
    LimitOrderBook,
    OrderStatus,
    Side,
)


def test_limit_orders_rest_without_crossing():
    book = LimitOrderBook()
    book.submit_order("B1", Side.BUY, 100, 10)
    book.submit_order("S1", Side.SELL, 105, 8)

    assert book.best_bid == 100
    assert book.best_ask == 105
    assert book.mid_price == 102.5


def test_buy_matches_best_ask_first():
    book = LimitOrderBook()
    book.submit_order("S1", Side.SELL, 105, 5)
    book.submit_order("S2", Side.SELL, 103, 5)

    trades = book.submit_order("B1", Side.BUY, 106, 5)

    assert len(trades) == 1
    assert trades[0].price == 103
    assert trades[0].quantity == 5
    assert trades[0].sell_order_id == "S2"


def test_price_time_priority():
    book = LimitOrderBook()
    book.submit_order("S1", Side.SELL, 100, 3)
    book.submit_order("S2", Side.SELL, 100, 4)

    trades = book.submit_order("B1", Side.BUY, 100, 5)

    assert [t.sell_order_id for t in trades] == ["S1", "S2"]
    assert [t.quantity for t in trades] == [3, 2]


def test_partial_fill_preserves_remaining_quantity():
    book = LimitOrderBook()
    book.submit_order("S1", Side.SELL, 100, 10)

    trades = book.submit_order("B1", Side.BUY, 100, 4)

    assert trades[0].quantity == 4
    assert book.active_orders["S1"].remaining == 6
    assert book.active_orders["S1"].status == OrderStatus.PARTIALLY_FILLED


def test_fully_filled_order_is_removed():
    book = LimitOrderBook()
    book.submit_order("S1", Side.SELL, 100, 5)
    book.submit_order("B1", Side.BUY, 100, 5)

    assert "S1" not in book.active_orders
    assert book.best_ask is None


def test_cancelled_order_cannot_be_executed():
    book = LimitOrderBook()
    book.submit_order("S1", Side.SELL, 100, 5)

    assert book.cancel_order("S1") is True
    assert book.cancel_order("S1") is False

    trades = book.submit_order("B1", Side.BUY, 100, 5)

    assert trades == []
    assert book.best_bid == 100
    assert book.best_ask is None


def test_cancelled_order_id_cannot_be_reused():
    book = LimitOrderBook()
    book.submit_order("S1", Side.SELL, 100, 5)
    book.cancel_order("S1")

    with pytest.raises(ValueError):
        book.submit_order("S1", Side.SELL, 100, 5)


def test_invalid_price_and_quantity_are_rejected():
    book = LimitOrderBook()

    with pytest.raises(ValueError):
        book.submit_order("B1", Side.BUY, 0, 5)

    with pytest.raises(ValueError):
        book.submit_order("B2", Side.BUY, 100, 0)


def test_trade_ids_are_unique():
    book = LimitOrderBook()
    book.submit_order("S1", Side.SELL, 100, 2)
    book.submit_order("S2", Side.SELL, 101, 2)

    book.submit_order("B1", Side.BUY, 101, 4)

    trade_ids = [trade.trade_id for trade in book.trades]
    assert len(trade_ids) == len(set(trade_ids))


def test_depth_aggregates_quantities():
    book = LimitOrderBook()
    book.submit_order("B1", Side.BUY, 99, 3)
    book.submit_order("B2", Side.BUY, 99, 4)
    book.submit_order("S1", Side.SELL, 102, 5)

    depth = book.get_depth()

    assert depth["bids"] == [(99, 7)]
    assert depth["asks"] == [(102, 5)]


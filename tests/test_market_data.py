
import pytest

from src.market.market_data import MarketDataProcessor


def sample_snapshot(mid=100, bid=99, ask=101):
    return {
        "mid_price": mid,
        "best_bid": bid,
        "best_ask": ask,
        "bids": [(bid, 10), (bid - 1, 5)],
        "asks": [(ask, 5), (ask + 1, 5)],
    }


def test_calculates_mid_price_and_spread():
    processor = MarketDataProcessor()
    result = processor.update(sample_snapshot())

    assert result.mid_price == 100
    assert result.spread == 2


def test_calculates_order_book_imbalance():
    processor = MarketDataProcessor()
    result = processor.update(sample_snapshot())

    # Bid depth = 15, ask depth = 10.
    assert result.order_book_imbalance == pytest.approx(1 / 5)


def test_calculates_buy_trade_pressure():
    processor = MarketDataProcessor()
    result = processor.update(
        sample_snapshot(),
        signed_trade_volume=8,
        total_trade_volume=10,
    )

    assert result.trade_imbalance == pytest.approx(0.8)


def test_calculates_sell_trade_pressure():
    processor = MarketDataProcessor()
    result = processor.update(
        sample_snapshot(),
        signed_trade_volume=-6,
        total_trade_volume=10,
    )

    assert result.trade_imbalance == pytest.approx(-0.6)


def test_calculates_price_change():
    processor = MarketDataProcessor()
    processor.update(sample_snapshot(mid=100))

    result = processor.update(sample_snapshot(mid=105))

    assert result.price_change == pytest.approx(0.05)


def test_calculates_rolling_volatility():
    processor = MarketDataProcessor(window=5)

    processor.update(sample_snapshot(mid=100))
    processor.update(sample_snapshot(mid=101))
    result = processor.update(sample_snapshot(mid=99))

    assert result.volatility > 0


def test_window_limits_stored_prices():
    processor = MarketDataProcessor(window=3)

    for price in range(100, 110):
        processor.update(sample_snapshot(mid=price))

    assert len(processor.mid_prices) == 4
    assert len(processor.returns) <= 3


def test_empty_book_has_zero_imbalance():
    processor = MarketDataProcessor()
    snapshot = {
        "mid_price": None,
        "best_bid": None,
        "best_ask": None,
        "bids": [],
        "asks": [],
    }

    result = processor.update(snapshot)

    assert result.order_book_imbalance == 0
    assert result.spread is None


def test_invalid_trade_volume_is_rejected():
    processor = MarketDataProcessor()

    with pytest.raises(ValueError):
        processor.update(
            sample_snapshot(),
            signed_trade_volume=12,
            total_trade_volume=10,
        )


def test_crossed_market_is_rejected():
    processor = MarketDataProcessor()

    with pytest.raises(ValueError):
        processor.update(sample_snapshot(mid=100, bid=102, ask=101))

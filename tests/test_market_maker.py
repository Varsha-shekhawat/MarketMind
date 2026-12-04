
import pytest

from src.market.market_data import MarketDataProcessor
from src.strategy.market_maker import AdaptiveMarketMaker


def test_market_maker_generates_quote_from_observation():
    processor = MarketDataProcessor()
    observation = processor.update({
        "mid_price": 10_000,
        "best_bid": 9_999,
        "best_ask": 10_001,
        "bids": [(9_999, 20)],
        "asks": [(10_001, 20)],
    })

    maker = AdaptiveMarketMaker()
    quote = maker.generate_quote(observation, inventory=0)

    assert quote.bid_price < quote.ask_price
    assert maker.last_quote == quote


def test_market_maker_uses_current_book_boundaries():
    processor = MarketDataProcessor()
    observation = processor.update({
        "mid_price": 10_000,
        "best_bid": 9_999,
        "best_ask": 10_001,
        "bids": [(9_999, 20)],
        "asks": [(10_001, 20)],
    })

    maker = AdaptiveMarketMaker()
    quote = maker.generate_quote(
        observation,
        inventory=0,
        best_bid=9_999,
        best_ask=10_001,
    )

    assert quote.bid_price < 10_001
    assert quote.ask_price > 9_999


def test_market_maker_rejects_missing_mid_price():
    processor = MarketDataProcessor()
    observation = processor.update({
        "mid_price": None,
        "best_bid": None,
        "best_ask": None,
        "bids": [],
        "asks": [],
    })

    maker = AdaptiveMarketMaker()

    with pytest.raises(ValueError):
        maker.generate_quote(observation, inventory=0)

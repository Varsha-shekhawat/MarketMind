
import pytest

from src.market.market_data import MarketDataProcessor
from src.strategy.baseline import (
    FixedSpreadMarketMaker,
    InventoryAwareMarketMaker,
)


@pytest.fixture
def observation():
    processor = MarketDataProcessor()
    return processor.update({
        "mid_price": 10_000,
        "best_bid": 9_999,
        "best_ask": 10_001,
        "bids": [(9_999, 20)],
        "asks": [(10_001, 20)],
    })


def test_fixed_spread_generates_two_sided_quote(observation):
    maker = FixedSpreadMarketMaker()
    quote = maker.generate_quote(observation, inventory=0)

    assert quote.bid_price < quote.ask_price
    assert quote.bid_size == 10
    assert quote.ask_size == 10


def test_fixed_spread_remains_constant(observation):
    maker = FixedSpreadMarketMaker(half_spread_ticks=4)

    first = maker.generate_quote(observation, inventory=0)
    second = maker.generate_quote(observation, inventory=50)

    assert first.reservation_price == second.reservation_price
    assert first.half_spread == second.half_spread


def test_inventory_aware_model_skews_long_position(observation):
    maker = InventoryAwareMarketMaker()

    neutral = maker.generate_quote(observation, inventory=0)
    long = maker.generate_quote(observation, inventory=50)

    assert long.reservation_price < neutral.reservation_price
    assert long.bid_size < neutral.bid_size
    assert long.ask_size > neutral.ask_size


def test_inventory_aware_model_skews_short_position(observation):
    maker = InventoryAwareMarketMaker()

    neutral = maker.generate_quote(observation, inventory=0)
    short = maker.generate_quote(observation, inventory=-50)

    assert short.reservation_price > neutral.reservation_price
    assert short.ask_size < neutral.ask_size
    assert short.bid_size > neutral.bid_size


def test_inventory_limit_disables_risk_increasing_quotes(observation):
    maker = InventoryAwareMarketMaker(max_inventory=100)

    long = maker.generate_quote(observation, inventory=100)
    short = maker.generate_quote(observation, inventory=-100)

    assert long.bid_size == 0
    assert short.ask_size == 0


def test_baselines_reject_excess_inventory(observation):
    maker = InventoryAwareMarketMaker(max_inventory=100)

    with pytest.raises(ValueError):
        maker.generate_quote(observation, inventory=101)


def test_baselines_reject_missing_mid_price():
    processor = MarketDataProcessor()
    empty = processor.update({
        "mid_price": None,
        "best_bid": None,
        "best_ask": None,
        "bids": [],
        "asks": [],
    })

    with pytest.raises(ValueError):
        FixedSpreadMarketMaker().generate_quote(empty, 0)

    with pytest.raises(ValueError):
        InventoryAwareMarketMaker().generate_quote(empty, 0)


def test_fixed_spread_rejects_invalid_configuration():
    with pytest.raises(ValueError):
        FixedSpreadMarketMaker(half_spread_ticks=0)

    with pytest.raises(ValueError):
        FixedSpreadMarketMaker(quote_size=0)


def test_inventory_baseline_rejects_invalid_configuration():
    with pytest.raises(ValueError):
        InventoryAwareMarketMaker(max_inventory=0)

    with pytest.raises(ValueError):
        InventoryAwareMarketMaker(inventory_skew_ticks=-1)

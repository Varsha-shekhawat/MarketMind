
import pytest

from src.strategy.pricing import AdaptivePricingModel, PricingConfig


def test_quote_is_valid_and_two_sided():
    model = AdaptivePricingModel()

    quote = model.calculate_quote(
        mid_price=10_000,
        inventory=0,
        volatility=0.001,
    )

    assert quote.bid_price > 0
    assert quote.ask_price > quote.bid_price
    assert quote.bid_size > 0
    assert quote.ask_size > 0


def test_positive_inventory_skews_reservation_price_down():
    model = AdaptivePricingModel()

    neutral = model.calculate_quote(10_000, 0, 0.001)
    long_position = model.calculate_quote(10_000, 50, 0.001)

    assert long_position.reservation_price < neutral.reservation_price


def test_negative_inventory_skews_reservation_price_up():
    model = AdaptivePricingModel()

    neutral = model.calculate_quote(10_000, 0, 0.001)
    short_position = model.calculate_quote(10_000, -50, 0.001)

    assert short_position.reservation_price > neutral.reservation_price


def test_higher_volatility_widens_spread():
    model = AdaptivePricingModel()

    calm = model.calculate_quote(10_000, 0, 0.0001)
    volatile = model.calculate_quote(10_000, 0, 0.01)

    calm_width = calm.ask_price - calm.bid_price
    volatile_width = volatile.ask_price - volatile.bid_price

    assert volatile_width > calm_width


def test_positive_inventory_reduces_bid_size():
    model = AdaptivePricingModel()

    neutral = model.calculate_quote(10_000, 0, 0.001)
    long_position = model.calculate_quote(10_000, 50, 0.001)

    assert long_position.bid_size < neutral.bid_size
    assert long_position.ask_size > neutral.ask_size


def test_negative_inventory_reduces_ask_size():
    model = AdaptivePricingModel()

    neutral = model.calculate_quote(10_000, 0, 0.001)
    short_position = model.calculate_quote(10_000, -50, 0.001)

    assert short_position.ask_size < neutral.ask_size
    assert short_position.bid_size > neutral.bid_size


def test_maximum_inventory_disables_risk_increasing_quote():
    model = AdaptivePricingModel()

    long_quote = model.calculate_quote(10_000, 100, 0.001)
    short_quote = model.calculate_quote(10_000, -100, 0.001)

    assert long_quote.bid_size == 0
    assert short_quote.ask_size == 0


def test_order_flow_changes_reservation_price():
    model = AdaptivePricingModel()

    neutral = model.calculate_quote(10_000, 0, 0.001)
    buying_pressure = model.calculate_quote(
        10_000, 0, 0.001,
        book_imbalance=1.0,
        trade_imbalance=1.0,
    )

    assert buying_pressure.reservation_price > neutral.reservation_price


def test_quotes_remain_passive_to_existing_book():
    model = AdaptivePricingModel()

    quote = model.calculate_quote(
        mid_price=10_000,
        inventory=0,
        volatility=0.001,
        best_bid=9_999,
        best_ask=10_001,
    )

    assert quote.bid_price < 10_001
    assert quote.ask_price > 9_999
    assert quote.bid_price < quote.ask_price


@pytest.mark.parametrize(
    "mid, inventory, volatility",
    [
        (0, 0, 0.001),
        (10_000, 101, 0.001),
        (10_000, 0, -0.01),
    ],
)
def test_invalid_market_inputs_are_rejected(mid, inventory, volatility):
    model = AdaptivePricingModel()

    with pytest.raises(ValueError):
        model.calculate_quote(mid, inventory, volatility)


def test_invalid_configuration_is_rejected():
    with pytest.raises(ValueError):
        AdaptivePricingModel(PricingConfig(gamma=0))

    with pytest.raises(ValueError):
        AdaptivePricingModel(PricingConfig(max_inventory=0))

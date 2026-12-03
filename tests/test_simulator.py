
import pytest

from src.market.simulator import ExchangeConfig, SimulatedExchange
from src.market.order_book import Side


def test_exchange_initializes_with_two_sided_liquidity():
    exchange = SimulatedExchange(seed=10)
    snapshot = exchange.snapshot()

    assert snapshot["best_bid"] is not None
    assert snapshot["best_ask"] is not None
    assert snapshot["best_bid"] < snapshot["best_ask"]


def test_market_order_executes_against_available_liquidity():
    exchange = SimulatedExchange(seed=10)

    trades, remaining = exchange.submit_market_order(
        "TEST-BUY", Side.BUY, 5
    )

    assert trades
    assert sum(trade.quantity for trade in trades) == 5
    assert remaining == 0


def test_market_order_does_not_create_resting_remainder():
    exchange = SimulatedExchange(seed=10)

    trades, remaining = exchange.submit_market_order(
        "LARGE-BUY", Side.BUY, 1_000_000
    )

    assert trades
    assert remaining > 0
    assert "LARGE-BUY" not in exchange.book.active_orders


def test_seeded_simulations_are_reproducible():
    first = SimulatedExchange(seed=123)
    second = SimulatedExchange(seed=123)

    first_prices = [first.advance_market() for _ in range(10)]
    second_prices = [second.advance_market() for _ in range(10)]

    assert first_prices == second_prices


def test_different_seeds_can_produce_different_prices():
    first = SimulatedExchange(seed=1)
    second = SimulatedExchange(seed=2)

    first_prices = [first.advance_market() for _ in range(10)]
    second_prices = [second.advance_market() for _ in range(10)]

    assert first_prices != second_prices


def test_market_price_remains_positive():
    exchange = SimulatedExchange(
        ExchangeConfig(volatility=0.5, jump_probability=1, jump_scale=0.5),
        seed=5,
    )

    for _ in range(100):
        assert exchange.advance_market() > 0


def test_invalid_exchange_configuration_is_rejected():
    with pytest.raises(ValueError):
        SimulatedExchange(ExchangeConfig(initial_price=0))

    with pytest.raises(ValueError):
        SimulatedExchange(ExchangeConfig(volatility=-0.1))

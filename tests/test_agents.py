
from src.agents.competing_agents import (
    InformedTrader,
    LiquidityTaker,
    MomentumTrader,
    RandomTrader,
)
from src.market.simulator import SimulatedExchange
from src.market.order_book import Side


def test_random_trader_places_limit_order():
    exchange = SimulatedExchange(seed=10)
    agent = RandomTrader(seed=10)

    agent.act(exchange)

    assert len(agent.name) > 0
    assert len(exchange.book.used_order_ids) > 0


def test_momentum_trader_waits_for_first_observation():
    exchange = SimulatedExchange(seed=10)
    agent = MomentumTrader(seed=10)

    assert agent.act(exchange) == []


def test_momentum_trader_buys_after_price_increase():
    exchange = SimulatedExchange(seed=10)
    agent = MomentumTrader(seed=10, threshold=0)

    agent.act(exchange)
    exchange.reference_price += 10

    trades = agent.act(exchange)

    assert trades
    assert all(trade.buy_order_id.startswith("MOMENTUM") for trade in trades)


def test_informed_trader_buys_when_private_value_is_higher():
    exchange = SimulatedExchange(seed=10)
    agent = InformedTrader(
        private_fair_value=exchange.reference_price + 100,
        seed=10,
    )

    trades = agent.act(exchange)

    assert trades
    assert all(trade.buy_order_id.startswith("INFORMED") for trade in trades)


def test_informed_trader_does_not_trade_without_sufficient_edge():
    exchange = SimulatedExchange(seed=10)
    agent = InformedTrader(
        private_fair_value=exchange.reference_price,
        edge_threshold=1,
    )

    assert agent.act(exchange) == []


def test_informed_signal_is_private_to_agent():
    exchange = SimulatedExchange(seed=10)
    agent = InformedTrader(private_fair_value=12_000)

    assert agent.private_fair_value == 12_000
    assert not hasattr(exchange, "private_fair_value")
    assert not hasattr(exchange.book, "private_fair_value")


def test_liquidity_taker_generates_market_activity():
    exchange = SimulatedExchange(seed=10)
    agent = LiquidityTaker(seed=10)

    trades = agent.act(exchange)

    assert trades
    assert all(trade.quantity > 0 for trade in trades)


def test_agent_order_ids_are_unique():
    exchange = SimulatedExchange(seed=10)
    agent = RandomTrader(seed=10)

    agent.act(exchange)
    agent.act(exchange)

    agent_ids = [
        order_id for order_id in exchange.book.used_order_ids
        if order_id.startswith("RANDOM-")
    ]

    assert len(agent_ids) == 2
    assert len(set(agent_ids)) == 2


def test_agents_are_reproducible_with_same_seed():
    first_exchange = SimulatedExchange(seed=10)
    second_exchange = SimulatedExchange(seed=10)

    first_agent = RandomTrader(seed=55)
    second_agent = RandomTrader(seed=55)

    first_agent.act(first_exchange)
    second_agent.act(second_exchange)

    assert first_exchange.book.get_depth() == second_exchange.book.get_depth()

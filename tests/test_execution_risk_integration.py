
import pytest

from src.execution.execution_engine import ExecutionEngine
from src.market.simulator import SimulatedExchange
from src.risk.risk_manager import RiskConfig, RiskManager
from src.risk.toxicity import ToxicityDetector
from src.strategy.pricing import Quote


@pytest.fixture
def quote():
    return Quote(
        bid_price=9995,
        ask_price=10005,
        bid_size=10,
        ask_size=10,
        reservation_price=10000.0,
        half_spread=5.0,
    )


def test_execution_engine_submits_only_risk_approved_sizes(quote):
    exchange = SimulatedExchange(seed=42)
    risk = RiskManager(RiskConfig(max_order_quantity=3))
    engine = ExecutionEngine(exchange, risk_manager=risk)

    result = engine.place_quotes(quote, mid_price=10000, volatility=0.001)

    assert result.risk_decision is not None
    assert result.risk_decision.approved
    assert all(
        order.quantity <= 3
        for order in exchange.book.active_orders.values()
        if order.order_id in engine.own_order_ids
    )


def test_halted_risk_manager_prevents_order_submission(quote):
    exchange = SimulatedExchange(seed=42)
    risk = RiskManager()
    engine = ExecutionEngine(exchange, risk_manager=risk)

    # Trigger the hard inventory halt before execution.
    risk.evaluate(
        quote,
        inventory=101,
        mid_price=10000,
        volatility=0.001,
    )

    result = engine.place_quotes(quote, mid_price=10000, volatility=0.001)

    assert not result.risk_decision.approved
    assert result.risk_decision.halted
    assert not engine.active_quote_order_ids


def test_risk_rejection_cancels_existing_quotes(quote):
    exchange = SimulatedExchange(seed=42)
    risk = RiskManager()
    engine = ExecutionEngine(exchange, risk_manager=risk)

    engine.place_quotes(quote)
    assert engine.active_quote_order_ids

    risk.evaluate(
        quote,
        inventory=101,
        mid_price=10000,
        volatility=0.001,
    )

    result = engine.place_quotes(quote)

    assert not result.risk_decision.approved
    assert not engine.active_quote_order_ids


def test_toxicity_reduces_submitted_quote_sizes(quote):
    exchange = SimulatedExchange(seed=42)
    engine = ExecutionEngine(exchange)

    detector = ToxicityDetector()
    toxicity = detector.observe(1.0, 1.0, 0.02)

    result = engine.place_quotes(
        quote,
        mid_price=10000,
        volatility=0.001,
        toxicity=toxicity,
    )

    assert result.risk_decision.approved
    assert "toxic_flow_defensive_mode" in result.risk_decision.reasons

    submitted = [
        order for order in exchange.book.active_orders.values()
        if order.order_id in engine.own_order_ids
    ]

    assert all(order.quantity <= quote.bid_size for order in submitted)
    assert all(order.quantity <= quote.ask_size for order in submitted)


def test_execution_rejects_quote_when_market_volatility_is_too_high(quote):
    exchange = SimulatedExchange(seed=42)
    risk = RiskManager(RiskConfig(max_volatility=0.01))
    engine = ExecutionEngine(exchange, risk_manager=risk)

    result = engine.place_quotes(
        quote, mid_price=10000, volatility=0.02
    )

    assert not result.risk_decision.approved
    assert result.risk_decision.halted
    assert not engine.active_quote_order_ids


def test_invalid_volatility_is_rejected_by_execution(quote):
    exchange = SimulatedExchange(seed=42)
    engine = ExecutionEngine(exchange)

    with pytest.raises(ValueError):
        engine.place_quotes(
            quote, mid_price=10000, volatility=-0.01
        )

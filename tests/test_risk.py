
import pytest

from src.risk.inventory import InventoryTracker
from src.risk.risk_manager import RiskConfig, RiskManager
from src.risk.toxicity import ToxicityConfig, ToxicityDetector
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


def test_inventory_tracker_buy_and_sell_accounting():
    tracker = InventoryTracker(initial_cash=100_000)

    tracker.apply_fill("BUY", 100, 10)
    assert tracker.inventory == 10
    assert tracker.cash == 99_000

    tracker.apply_fill("SELL", 110, 4)
    assert tracker.inventory == 6
    assert tracker.cash == 99_440


def test_inventory_tracker_marked_equity():
    tracker = InventoryTracker(initial_cash=100_000)
    tracker.apply_fill("BUY", 100, 10)

    assert tracker.marked_equity(110) == 100_100


def test_inventory_tracker_market_value():
    tracker = InventoryTracker()
    tracker.apply_fill("SELL", 100, 5)

    assert tracker.market_value(120) == 600


def test_inventory_tracker_rejects_invalid_fills():
    tracker = InventoryTracker()

    with pytest.raises(ValueError):
        tracker.apply_fill("HOLD", 100, 1)

    with pytest.raises(ValueError):
        tracker.apply_fill("BUY", 0, 1)

    with pytest.raises(ValueError):
        tracker.apply_fill("BUY", 100, 0)


def test_inventory_tracker_reset():
    tracker = InventoryTracker(initial_cash=50_000)
    tracker.apply_fill("BUY", 100, 10)
    tracker.reset()

    assert tracker.inventory == 0
    assert tracker.cash == 50_000


def test_toxicity_detector_identifies_one_sided_flow():
    detector = ToxicityDetector()
    result = detector.observe(
        book_imbalance=1.0,
        trade_imbalance=1.0,
        volatility=0.02,
    )

    assert result.score >= 0.70
    assert result.is_toxic
    assert "strong_book_imbalance" in result.reasons
    assert "strong_trade_imbalance" in result.reasons


def test_toxicity_detector_uses_consecutive_fills():
    detector = ToxicityDetector()
    detector.record_fill(5)

    result = detector.observe(0.0, 0.0, 0.0)

    assert result.score > 0
    assert "consecutive_fills" in result.reasons


def test_toxicity_detector_recovers_after_safe_observations():
    detector = ToxicityDetector(
        ToxicityConfig(recovery_observations=3)
    )

    detector.observe(1.0, 1.0, 0.02)
    assert detector.observe(0.0, 0.0, 0.0).is_toxic
    assert detector.observe(0.0, 0.0, 0.0).is_toxic

    result = detector.observe(0.0, 0.0, 0.0)

    assert result.should_recover
    assert not result.is_toxic


def test_toxicity_detector_rejects_invalid_inputs():
    detector = ToxicityDetector()

    with pytest.raises(ValueError):
        detector.observe(1.5, 0.0, 0.01)

    with pytest.raises(ValueError):
        detector.observe(0.0, 0.0, -0.01)

    with pytest.raises(ValueError):
        detector.record_fill(-1)


def test_risk_manager_caps_order_sizes(quote):
    manager = RiskManager(
        RiskConfig(max_order_quantity=5)
    )

    decision = manager.evaluate(
        quote, inventory=0, mid_price=10000, volatility=0.001
    )

    assert decision.approved
    assert decision.quote.bid_size == 5
    assert decision.quote.ask_size == 5


def test_risk_manager_enforces_inventory_capacity(quote):
    manager = RiskManager(RiskConfig(max_inventory=100))

    long = manager.evaluate(
        quote, inventory=95, mid_price=10000, volatility=0.001
    )
    short = manager.evaluate(
        quote, inventory=-95, mid_price=10000, volatility=0.001
    )

    assert long.quote.bid_size == 5
    assert short.quote.ask_size == 5


def test_risk_manager_halts_when_inventory_limit_breached(quote):
    manager = RiskManager()

    decision = manager.evaluate(
        quote, inventory=101, mid_price=10000, volatility=0.001
    )

    assert not decision.approved
    assert decision.halted
    assert decision.quote is None


def test_risk_manager_halts_at_maximum_loss(quote):
    manager = RiskManager(RiskConfig(max_loss=1000))

    decision = manager.evaluate(
        quote,
        inventory=0,
        mid_price=10000,
        volatility=0.001,
        current_pnl=-1000,
    )

    assert decision.halted
    assert "maximum_loss_reached" in decision.reasons


def test_risk_manager_halts_at_drawdown_limit(quote):
    manager = RiskManager(RiskConfig(max_drawdown=0.10))

    decision = manager.evaluate(
        quote,
        inventory=0,
        mid_price=10000,
        volatility=0.001,
        current_equity=90_000,
        peak_equity=100_000,
    )

    assert decision.halted
    assert "maximum_drawdown_reached" in decision.reasons


def test_risk_manager_halts_at_volatility_limit(quote):
    manager = RiskManager(RiskConfig(max_volatility=0.05))

    decision = manager.evaluate(
        quote, inventory=0, mid_price=10000, volatility=0.05
    )

    assert decision.halted
    assert "volatility_limit_reached" in decision.reasons


def test_halted_risk_manager_rejects_future_quotes(quote):
    manager = RiskManager()

    manager.evaluate(
        quote, inventory=101, mid_price=10000, volatility=0.001
    )

    decision = manager.evaluate(
        quote, inventory=0, mid_price=10000, volatility=0.001
    )

    assert not decision.approved
    assert decision.halted


def test_risk_manager_requires_explicit_resume(quote):
    manager = RiskManager()

    manager.evaluate(
        quote, inventory=101, mid_price=10000, volatility=0.001
    )
    manager.resume()

    decision = manager.evaluate(
        quote, inventory=0, mid_price=10000, volatility=0.001
    )

    assert decision.approved


def test_toxicity_causes_defensive_quotes(quote):
    manager = RiskManager()
    detector = ToxicityDetector()
    toxicity = detector.observe(1.0, 1.0, 0.02)

    decision = manager.evaluate(
        quote,
        inventory=0,
        mid_price=10000,
        volatility=0.001,
        toxicity=toxicity,
    )

    assert decision.approved
    assert decision.quote.bid_size <= quote.bid_size
    assert decision.quote.ask_size <= quote.ask_size
    assert "toxic_flow_defensive_mode" in decision.reasons


def test_risk_manager_enforces_notional_exposure(quote):
    manager = RiskManager(
        RiskConfig(max_notional_exposure=500_000)
    )

    decision = manager.evaluate(
        quote, inventory=40, mid_price=10_000, volatility=0.001
    )

    assert decision.quote is not None
    assert decision.quote.bid_size <= 10


def test_risk_manager_rejects_invalid_equity_pair(quote):
    manager = RiskManager()

    with pytest.raises(ValueError):
        manager.evaluate(
            quote,
            inventory=0,
            mid_price=10000,
            volatility=0.001,
            current_equity=90_000,
        )

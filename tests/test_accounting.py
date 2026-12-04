
import pytest

from src.analytics.accounting import AccountingLedger


def test_buy_updates_cash_and_inventory():
    ledger = AccountingLedger(initial_cash=100_000, fee_rate_bps=0)

    ledger.record_fill(1, "BUY", 100, 10)

    assert ledger.cash == 99_000
    assert ledger.inventory == 10
    assert ledger.average_cost == 100


def test_sell_updates_cash_and_inventory():
    ledger = AccountingLedger(initial_cash=100_000, fee_rate_bps=0)

    ledger.record_fill(1, "SELL", 100, 5)

    assert ledger.cash == 100_500
    assert ledger.inventory == -5
    assert ledger.average_cost == 100


def test_weighted_average_buy_cost():
    ledger = AccountingLedger(fee_rate_bps=0)

    ledger.record_fill(1, "BUY", 100, 10)
    ledger.record_fill(2, "BUY", 120, 10)

    assert ledger.average_cost == 110
    assert ledger.inventory == 20


def test_realized_profit_on_long_position():
    ledger = AccountingLedger(fee_rate_bps=0)

    ledger.record_fill(1, "BUY", 100, 10)
    ledger.record_fill(2, "SELL", 120, 4)

    assert ledger.realized_pnl == 80
    assert ledger.inventory == 6
    assert ledger.average_cost == 100


def test_realized_loss_on_long_position():
    ledger = AccountingLedger(fee_rate_bps=0)

    ledger.record_fill(1, "BUY", 100, 10)
    ledger.record_fill(2, "SELL", 90, 5)

    assert ledger.realized_pnl == -50


def test_realized_profit_on_short_position():
    ledger = AccountingLedger(fee_rate_bps=0)

    ledger.record_fill(1, "SELL", 120, 10)
    ledger.record_fill(2, "BUY", 100, 4)

    assert ledger.realized_pnl == 80
    assert ledger.inventory == -6
    assert ledger.average_cost == 120


def test_position_reversal_from_long_to_short():
    ledger = AccountingLedger(fee_rate_bps=0)

    ledger.record_fill(1, "BUY", 100, 5)
    ledger.record_fill(2, "SELL", 110, 8)

    assert ledger.realized_pnl == 50
    assert ledger.inventory == -3
    assert ledger.average_cost == 110


def test_position_reversal_from_short_to_long():
    ledger = AccountingLedger(fee_rate_bps=0)

    ledger.record_fill(1, "SELL", 110, 5)
    ledger.record_fill(2, "BUY", 100, 8)

    assert ledger.realized_pnl == 50
    assert ledger.inventory == 3
    assert ledger.average_cost == 100


def test_fees_are_deducted_from_cash():
    ledger = AccountingLedger(
        initial_cash=100_000,
        fee_rate_bps=10,
    )

    fill = ledger.record_fill(1, "BUY", 100, 10)

    assert fill.fee == pytest.approx(1.0)
    assert ledger.cash == pytest.approx(98_999)
    assert ledger.fees_paid == pytest.approx(1.0)


def test_unrealized_pnl():
    ledger = AccountingLedger(fee_rate_bps=0)
    ledger.record_fill(1, "BUY", 100, 10)

    assert ledger.unrealized_pnl(110) == 100


def test_marked_equity_and_net_pnl():
    ledger = AccountingLedger(fee_rate_bps=0)
    ledger.record_fill(1, "BUY", 100, 10)

    assert ledger.marked_equity(110) == 100_100
    assert ledger.net_pnl(110) == 100


def test_equity_curve_records_observations():
    ledger = AccountingLedger(fee_rate_bps=0)
    ledger.record_fill(1, "BUY", 100, 10)

    equity = ledger.record_equity(105)

    assert equity == 100_050
    assert len(ledger.equity_curve) == 2


def test_duplicate_trade_is_rejected():
    ledger = AccountingLedger(fee_rate_bps=0)
    ledger.record_fill(1, "BUY", 100, 5)

    with pytest.raises(ValueError):
        ledger.record_fill(1, "BUY", 100, 5)


def test_invalid_fills_are_rejected():
    ledger = AccountingLedger()

    with pytest.raises(ValueError):
        ledger.record_fill(1, "HOLD", 100, 1)

    with pytest.raises(ValueError):
        ledger.record_fill(2, "BUY", 0, 1)

    with pytest.raises(ValueError):
        ledger.record_fill(3, "BUY", 100, 0)


def test_average_cost_resets_when_position_closes():
    ledger = AccountingLedger(fee_rate_bps=0)

    ledger.record_fill(1, "BUY", 100, 5)
    ledger.record_fill(2, "SELL", 110, 5)

    assert ledger.inventory == 0
    assert ledger.average_cost == 0
    assert ledger.realized_pnl == 50

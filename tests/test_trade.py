"""
Unit tests covering:
- Invalid state transitions
- Unauthorized actions
- Trade detail validation
- History, versioning, and diff
"""
import pytest
from datetime import date

from trade_approval.exceptions import InvalidTransition, UnauthorizedAction
from trade_approval.trade import Direction, TradeDetails, TradeState
from trade_approval.store import TradeStore


# Fixtures
@pytest.fixture
def store():
    return TradeStore()


@pytest.fixture
def base_details():
    return TradeDetails(
        trading_entity="Acme Corp",
        counterparty="Global Bank",
        direction=Direction.BUY,
        notional_currency="EUR",
        notional_amount=1_000_000,
        underlying="EURUSD",
        trade_date=date(2025, 1, 1),
        value_date=date(2025, 1, 3),
        delivery_date=date(2025, 1, 10),
    )


@pytest.fixture
def draft_trade(store, base_details):
    return store.create(base_details, requester_id="User1")

# Invalid state transitions
class TestInvalidTransitions:
    def test_cannot_approve_from_draft(self, draft_trade):
        with pytest.raises(InvalidTransition):
            draft_trade.approve("User2")

    def test_cannot_submit_twice(self, draft_trade):
        draft_trade.submit("User1")
        with pytest.raises(InvalidTransition):
            draft_trade.submit("User1")

    def test_cannot_book_before_sent(self, draft_trade):
        draft_trade.submit("User1")
        draft_trade.approve("User2")
        with pytest.raises(InvalidTransition):
            draft_trade.book("User1", strike=1.05)

    def test_cannot_act_on_cancelled_trade(self, draft_trade):
        draft_trade.submit("User1")
        draft_trade.cancel("User1")
        with pytest.raises(InvalidTransition):
            draft_trade.approve("User2")

    def test_cannot_act_on_executed_trade(self, draft_trade):
        draft_trade.submit("User1")
        draft_trade.approve("User2")
        draft_trade.send_to_execute("User2")
        draft_trade.book("User1", strike=1.05)
        with pytest.raises(InvalidTransition):
            draft_trade.cancel("User1")


# Unauthorized actions
class TestUnauthorizedActions:
    def test_wrong_user_cannot_submit(self, draft_trade):
        with pytest.raises(UnauthorizedAction):
            draft_trade.submit("User2")

    def test_requester_cannot_approve_own_trade(self, draft_trade):
        draft_trade.submit("User1")
        with pytest.raises(UnauthorizedAction):
            draft_trade.approve("User1")

    def test_requester_cannot_send_to_execute(self, draft_trade):
        draft_trade.submit("User1")
        draft_trade.approve("User2")
        with pytest.raises(UnauthorizedAction):
            draft_trade.send_to_execute("User1")

    def test_requester_cannot_update(self, draft_trade):
        draft_trade.submit("User1")
        with pytest.raises(UnauthorizedAction):
            draft_trade.update("User1", notional_amount=999)

    def test_third_party_cannot_cancel(self, draft_trade):
        draft_trade.submit("User1")
        with pytest.raises(UnauthorizedAction):
            draft_trade.cancel("User3")

    def test_approver_cannot_reapprove_after_update(self, draft_trade):
        draft_trade.submit("User1")
        draft_trade.update("User2", notional_amount=1_200_000)
        with pytest.raises(UnauthorizedAction):
            draft_trade.approve("User2")


# Trade detail validation
class TestTradeDetailsValidation:
    def test_invalid_date_order_raises(self):
        with pytest.raises(ValueError, match="Dates must satisfy"):
            TradeDetails(
                trading_entity="Acme",
                counterparty="Bank",
                direction=Direction.BUY,
                notional_currency="EUR",
                notional_amount=1_000_000,
                underlying="EURUSD",
                trade_date=date(2025, 1, 10),
                value_date=date(2025, 1, 3),   # before trade_date
                delivery_date=date(2025, 1, 15),
            )

    def test_invalid_currency_raises(self):
        with pytest.raises(ValueError, match="not a valid ISO currency"):
            TradeDetails(
                trading_entity="Acme",
                counterparty="Bank",
                direction=Direction.BUY,
                notional_currency="XYZ",
                notional_amount=1_000_000,
                underlying="XYZUSD",
                trade_date=date(2025, 1, 1),
                value_date=date(2025, 1, 3),
                delivery_date=date(2025, 1, 10),
            )

    def test_currency_not_in_underlying_raises(self):
        with pytest.raises(ValueError, match="must be part of underlying"):
            TradeDetails(
                trading_entity="Acme",
                counterparty="Bank",
                direction=Direction.BUY,
                notional_currency="GBP",
                notional_amount=1_000_000,
                underlying="EURUSD",  # GBP not in EURUSD
                trade_date=date(2025, 1, 1),
                value_date=date(2025, 1, 3),
                delivery_date=date(2025, 1, 10),
            )

    def test_zero_notional_raises(self):
        with pytest.raises(ValueError, match="greater than zero"):
            TradeDetails(
                trading_entity="Acme",
                counterparty="Bank",
                direction=Direction.BUY,
                notional_currency="EUR",
                notional_amount=0,
                underlying="EURUSD",
                trade_date=date(2025, 1, 1),
                value_date=date(2025, 1, 3),
                delivery_date=date(2025, 1, 10),
            )

    def test_invalid_underlying_length_raises(self):
        with pytest.raises(ValueError, match="6-character"):
            TradeDetails(
                trading_entity="Acme",
                counterparty="Bank",
                direction=Direction.BUY,
                notional_currency="EUR",
                notional_amount=1_000_000,
                underlying="EUR",  # not a pair
                trade_date=date(2025, 1, 1),
                value_date=date(2025, 1, 3),
                delivery_date=date(2025, 1, 10),
            )


# Cancel from various states
class TestCancel:
    def test_requester_can_cancel_pending(self, draft_trade):
        draft_trade.submit("User1")
        draft_trade.cancel("User1")
        assert draft_trade.state == TradeState.CANCELLED

    def test_approver_can_cancel_approved(self, draft_trade):
        draft_trade.submit("User1")
        draft_trade.approve("User2")
        draft_trade.cancel("User2")
        assert draft_trade.state == TradeState.CANCELLED

    def test_cancel_records_notes(self, draft_trade):
        draft_trade.submit("User1")
        draft_trade.cancel("User1", notes="Client withdrew request")
        history = draft_trade.get_history()
        assert history[-1]["notes"] == "Client withdrew request"

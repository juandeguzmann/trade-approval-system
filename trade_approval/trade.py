from __future__ import annotations

import uuid
from datetime import datetime, timezone, date
from typing import Optional

from pydantic import BaseModel, field_validator, model_validator

from trade_approval.enums import Direction, TradeState
from trade_approval.exceptions import InvalidTransition, UnauthorizedAction


# Mapping each state to the set of actions allowed from it
VALID_TRANSITIONS: dict[TradeState, set[str]] = {
    TradeState.DRAFT: {"submit"},
    TradeState.PENDING_APPROVAL: {"approve", "cancel", "update"},
    TradeState.NEEDS_REAPPROVAL: {"approve", "cancel"},
    TradeState.APPROVED: {"send_to_execute", "cancel"},
    TradeState.SENT_TO_COUNTERPARTY: {"book", "cancel"},
    TradeState.EXECUTED: set(),
    TradeState.CANCELLED: set(),
}

VALID_CURRENCIES = {
    "AUD", "CAD", "CHF", "CNY", "DKK", "EUR", "GBP",
    "HKD", "JPY", "MXN", "NOK", "NZD", "SEK", "SGD",
    "TRY", "USD", "ZAR",
}

class TradeDetails(BaseModel):
    trading_entity: str
    counterparty: str
    direction: Direction
    notional_currency: str
    notional_amount: float
    underlying: str
    trade_date: date
    value_date: date
    delivery_date: date
    strike: Optional[float] = None
    style: str = "Forward" # could be spot etc.

    @field_validator("notional_currency")
    @classmethod
    def validate_currency(cls, v: str) -> str:
        if v.upper() not in VALID_CURRENCIES:
            raise ValueError(f"'{v}' is not a valid ISO currency code")
        return v.upper()

    @field_validator("notional_amount")
    @classmethod
    def validate_notional(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("notional_amount must be greater than zero")
        return v

    @field_validator("underlying")
    @classmethod
    def validate_underlying(cls, v: str) -> str:
        if len(v) != 6:
            raise ValueError("underlying must be a 6-character currency pair (e.g. EURUSD)")
        pair_currencies = {v[:3].upper(), v[3:].upper()}
        if not pair_currencies.issubset(VALID_CURRENCIES):
            raise ValueError(f"underlying '{v}' contains invalid currency codes")
        return v.upper()

    @model_validator(mode="after")
    def validate_currency_in_underlying(self) -> TradeDetails:
        if self.notional_currency.upper() not in self.underlying.upper():
            raise ValueError(
                f"notional_currency '{self.notional_currency}' must be part of underlying '{self.underlying}'"
            )
        return self

    @model_validator(mode="after")
    def validate_dates(self) -> TradeDetails:
        if not (self.trade_date <= self.value_date <= self.delivery_date):
            raise ValueError("Dates must satisfy: trade_date <= value_date <= delivery_date")
        return self

    def copy_with(self, **overrides) -> TradeDetails:
        # When we update the TradeDetails, we want to create a new version of the trade detail without modifying the old one.
        # This is done so that we can still show the history of each individual trade. 
        return self.model_copy(update=overrides)


class HistoryEntry(BaseModel):
    action: str
    user_id: str
    timestamp: datetime
    state_before: TradeState
    state_after: TradeState
    snapshot: dict = {}
    notes: str = ""


class Trade:
    def __init__(self, details: TradeDetails, requester_id: str):
        self.id = str(uuid.uuid4())
        self.state = TradeState.DRAFT
        self.details = details
        self.requester_id = requester_id
        self.approver_id: Optional[str] = None
        self.history: list[HistoryEntry] = []
        self._versions: list[TradeDetails] = [details]  # version 0 = initial
    
    def _require_state(self, action: str) -> None:
        if action not in VALID_TRANSITIONS[self.state]:
            raise InvalidTransition(action, self.state.value)

    def _transition(
        self,
        new_state: TradeState,
        action: str,
        user_id: str,
        notes: str = "",
    ) -> None:
        entry = HistoryEntry(
            action=action,
            user_id=user_id,
            timestamp=datetime.now(timezone.utc),
            state_before=self.state,
            state_after=new_state,
            snapshot=self.details.model_dump(),
            notes=notes,
        )
        self.history.append(entry)
        self.state = new_state

    # Actions

    def submit(self, user_id: str) -> None:
        self._require_state("submit")
        if user_id != self.requester_id:
            raise UnauthorizedAction(user_id, "submit")
        self._transition(TradeState.PENDING_APPROVAL, "submit", user_id)

    def approve(self, user_id: str) -> None:
        self._require_state("approve")
        if self.state == TradeState.PENDING_APPROVAL:
            # First approval — approver must differ from requester
            if user_id == self.requester_id:
                raise UnauthorizedAction(user_id, "approve (cannot approve your own trade)")
            self.approver_id = user_id
        elif self.state == TradeState.NEEDS_REAPPROVAL:
            # Reapproval must come from the original requester
            if user_id != self.requester_id:
                raise UnauthorizedAction(user_id, "approve (only the original requester can reapprove)")
        self._transition(TradeState.APPROVED, "approve", user_id)

    def cancel(self, user_id: str, notes: str = "") -> None:
        self._require_state("cancel")
        if user_id not in {self.requester_id, self.approver_id}:
            raise UnauthorizedAction(user_id, "cancel")
        self._transition(TradeState.CANCELLED, "cancel", user_id, notes=notes)

    def update(self, user_id: str, **field_overrides) -> None:
        """Approver updates trade details — pushes back to NeedsReapproval."""
        self._require_state("update")
        if user_id == self.requester_id:
            raise UnauthorizedAction(user_id, "update (only the approver can update trade details)")
        self.approver_id = user_id
        updated = self.details.copy_with(**field_overrides)
        self.details = updated
        self._versions.append(updated)
        self._transition(TradeState.NEEDS_REAPPROVAL, "update", user_id)

    def send_to_execute(self, user_id: str) -> None:
        self._require_state("send_to_execute")
        if user_id != self.approver_id:
            raise UnauthorizedAction(user_id, "send_to_execute")
        self._transition(TradeState.SENT_TO_COUNTERPARTY, "send_to_execute", user_id)

    def book(self, user_id: str, strike: float, notes: str = "") -> None:
        """Book the executed trade and record the agreed strike rate."""
        self._require_state("book")
        if user_id not in {self.requester_id, self.approver_id}:
            raise UnauthorizedAction(user_id, "book")
        booked_details = self.details.copy_with(strike=strike)
        self.details = booked_details
        self._versions.append(booked_details)
        self._transition(TradeState.EXECUTED, "book", user_id, notes=notes)

    # History & versioning

    def get_history(self) -> list[dict]:
        """Tabular history of all actions."""
        return [entry.model_dump() for entry in self.history]

    def get_version(self, version: int) -> dict:
        """Return trade details snapshot at a given version index."""
        if version < 0 or version >= len(self._versions):
            raise IndexError(f"Version {version} does not exist (0–{len(self._versions) - 1})")
        return self._versions[version].model_dump()

    def get_diff(self, version_a: int, version_b: int) -> dict[str, tuple]:
        """Return fields that differ between two versions as {field: (old, new)}."""
        a = self._versions[version_a].model_dump()
        b = self._versions[version_b].model_dump()
        return {k: (a[k], b[k]) for k in a if a[k] != b[k]}

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "state": self.state.value,
            "requester_id": self.requester_id,
            "approver_id": self.approver_id,
            "details": self.details.model_dump(),
            "version_count": len(self._versions),
        }

from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel

from trade_approval.enums import Direction, TradeState

class  CreateTradeRequest(BaseModel):
    requester_id: str
    trading_entity: str
    counterparty: str
    direction: Direction
    notional_currency: str
    notional_amount: float
    underlying: str
    trade_date: date
    value_date: date
    delivery_date: date


class UserRequest(BaseModel):
    user_id: str
    notes: str = ""


class UpdateTradeRequest(BaseModel):
    user_id: str
    trading_entity: Optional[str] = None
    counterparty: Optional[str] = None
    direction: Optional[Direction] = None
    notional_currency: Optional[str] = None
    notional_amount: Optional[float] = None
    underlying: Optional[str] = None
    trade_date: Optional[date] = None
    value_date: Optional[date] = None
    delivery_date: Optional[date] = None


class BookRequest(BaseModel):
    user_id: str
    strike: float
    notes: str = ""
from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from trade_approval.exceptions import InvalidTransition, TradeNotFound, UnauthorizedAction
from trade_approval.trade import TradeDetails
from trade_approval.store import TradeStore
from trade_approval.request_models import (
    CreateTradeRequest,
    UserRequest,
    UpdateTradeRequest,
    BookRequest
)

app = FastAPI(
    title="Trade Approval API",
    description="Workflow engine for submitting, approving, and executing forward contract trades.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

store = TradeStore()

# Error handler helper

def _handle_trade_errors(fn):
    """Wrap common trade exceptions into HTTP responses."""
    import functools

    @functools.wraps(fn)
    async def wrapper(*args, **kwargs):
        try:
            return await fn(*args, **kwargs)
        except TradeNotFound as e:
            raise HTTPException(status_code=404, detail=str(e))
        except (InvalidTransition, UnauthorizedAction) as e:
            raise HTTPException(status_code=422, detail=str(e))
        except (ValueError, IndexError) as e:
            raise HTTPException(status_code=400, detail=str(e))

    return wrapper


# Trade routes

@app.post("/trades", tags=["Trades"])
@_handle_trade_errors
async def create_trade(body: CreateTradeRequest):
    """Create a new trade in Draft state."""
    details = TradeDetails(
        trading_entity=body.trading_entity,
        counterparty=body.counterparty,
        direction=body.direction,
        notional_currency=body.notional_currency,
        notional_amount=body.notional_amount,
        underlying=body.underlying,
        trade_date=body.trade_date,
        value_date=body.value_date,
        delivery_date=body.delivery_date,
    )
    trade = store.create(details, requester_id=body.requester_id)
    return trade.to_dict()


@app.get("/trades", tags=["Trades"])
async def list_trades(state: Optional[str] = None):
    """List all trades, optionally filtered by state."""
    if state:
        return store.list_by_state(state)
    return store.list_all()


@app.get("/trades/{trade_id}", tags=["Trades"])
@_handle_trade_errors
async def get_trade(trade_id: str):
    """Get current state and details of a trade."""
    return store.get(trade_id).to_dict()


# Action routes

@app.post("/trades/{trade_id}/submit", tags=["Actions"])
@_handle_trade_errors
async def submit(trade_id: str, body: UserRequest):
    trade = store.get(trade_id)
    trade.submit(user_id=body.user_id)
    return trade.to_dict()


@app.post("/trades/{trade_id}/approve", tags=["Actions"])
@_handle_trade_errors
async def approve(trade_id: str, body: UserRequest):
    trade = store.get(trade_id)
    trade.approve(user_id=body.user_id)
    return trade.to_dict()


@app.post("/trades/{trade_id}/cancel", tags=["Actions"])
@_handle_trade_errors
async def cancel(trade_id: str, body: UserRequest):
    trade = store.get(trade_id)
    trade.cancel(user_id=body.user_id, notes=body.notes)
    return trade.to_dict()


@app.post("/trades/{trade_id}/update", tags=["Actions"])
@_handle_trade_errors
async def update_trade(trade_id: str, body: UpdateTradeRequest):
    trade = store.get(trade_id)
    overrides = body.model_dump(exclude={"user_id"}, exclude_none=True)
    trade.update(user_id=body.user_id, **overrides)
    return trade.to_dict()


@app.post("/trades/{trade_id}/send-to-execute", tags=["Actions"])
@_handle_trade_errors
async def send_to_execute(trade_id: str, body: UserRequest):
    trade = store.get(trade_id)
    trade.send_to_execute(user_id=body.user_id)
    return trade.to_dict()


@app.post("/trades/{trade_id}/book", tags=["Actions"])
@_handle_trade_errors
async def book(trade_id: str, body: BookRequest):
    trade = store.get(trade_id)
    trade.book(user_id=body.user_id, strike=body.strike, notes=body.notes)
    return trade.to_dict()


# History & versioning routes

@app.get("/trades/{trade_id}/history", tags=["History"])
@_handle_trade_errors
async def get_history(trade_id: str):
    """Full action history with timestamps and state transitions."""
    return store.get(trade_id).get_history()


@app.get("/trades/{trade_id}/versions/{version}", tags=["History"])
@_handle_trade_errors
async def get_version(trade_id: str, version: int):
    """Trade details snapshot at a specific version."""
    return store.get(trade_id).get_version(version)


@app.get("/trades/{trade_id}/diff", tags=["History"])
@_handle_trade_errors
async def get_diff(trade_id: str, v1: int = 0, v2: int = 1):
    """Show field-level differences between two versions of a trade."""
    return store.get(trade_id).get_diff(v1, v2)

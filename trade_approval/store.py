from __future__ import annotations

from trade_approval.exceptions import TradeNotFound
from trade_approval.trade import TradeDetails, Trade


class TradeStore:
    # Initialised with a dictionary, key-val pair of trade-id and Trade(TradeDetail, Request_id)
    def __init__(self):
        self._trades: dict[str, Trade] = {}

    # Create draft trade and save it into memory
    def create(self, details: TradeDetails, requester_id: str) -> Trade:
        trade = Trade(details=details, requester_id=requester_id)
        self._trades[trade.id] = trade
        return trade

    # Get trade from memory
    def get(self, trade_id: str) -> Trade:
        trade = self._trades.get(trade_id)
        if trade is None:
            raise TradeNotFound(trade_id)
        return trade

    # Get all trades from memory
    def list_all(self) -> list[dict]:
        return [t.to_dict() for t in self._trades.values()]

    def list_by_state(self, state: str) -> list[dict]:
        return [t.to_dict() for t in self._trades.values() if t.state.value == state]

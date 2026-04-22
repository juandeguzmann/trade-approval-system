class TradeError(Exception):
    """Base exception for all trade workflow errors."""


class InvalidTransition(TradeError):
    """Action is not allowed from the current state."""

    def __init__(self, action: str, state: str):
        super().__init__(f"Cannot perform '{action}' from state '{state}'")


class UnauthorizedAction(TradeError):
    """User is not permitted to perform this action."""

    def __init__(self, user_id: str, action: str):
        super().__init__(f"User '{user_id}' is not authorized to perform '{action}'")


class TradeNotFound(TradeError):
    """Trade ID does not exist in the store."""

    def __init__(self, trade_id: str):
        super().__init__(f"Trade '{trade_id}' not found")

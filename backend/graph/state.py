import operator
from datetime import datetime
from typing import Annotated, TypedDict


class SignalState(TypedDict):
    symbol: str
    asset_name: str | None
    price_at_call: float
    price_at_call_timestamp: datetime | None
    metrics: dict
    bull_args: Annotated[list[str], operator.add]
    bear_args: Annotated[list[str], operator.add]
    round: int
    held_qty: float  # shares of this symbol the user currently holds (long only; 0 if none)
    decision: str  # BUY | HOLD | SELL (exit, only if held) | AVOID (bearish, not held)
    confidence: float
    rationale: str
    mode: str  # "live" | "backtest"
    recommendation_id: str | None
    proposed_qty: float | None
    entry_price_hint: float | None
    stop_price: float | None
    take_profit_price: float | None
    recommended_timeline: str | None
    human_decision: str | None  # "approve" | "reject", set by human_approval_node on resume
    order_id: str | None
    execution_status: str | None  # "submitted" | "rejected" | "failed"
    execution_error: str | None

import logging
import math
from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from db.models import ForwardTestCall, ForwardTestOutcome
from db.session import SessionLocal
from graph.providers import Bar
from services.broker_service import build_provider_for_user

logger = logging.getLogger(__name__)
HORIZONS = (1, 5, 20)
BEARISH_DECISIONS = {"SELL", "AVOID"}
VALID_DECISIONS = {"BUY", "HOLD", *BEARISH_DECISIONS}


def run_forward_test_scoring_background() -> None:
    with SessionLocal() as db:
        score_due_forward_test_calls(db)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def record_forward_test_call(
    db: Session,
    user_id: str,
    result: dict,
    source: str,
) -> ForwardTestCall | None:
    decision = result.get("decision")
    price = result.get("price_at_call")
    price_bar_at = result.get("price_at_call_timestamp")
    confidence = result.get("confidence")

    if result.get("mode", "live") != "live":
        return None
    if decision not in VALID_DECISIONS:
        return None
    if price is None or not math.isfinite(float(price)) or float(price) <= 0:
        return None
    if confidence is None or not math.isfinite(float(confidence)):
        return None
    if price_bar_at is None:
        return None

    recommendation_id = result.get("recommendation_id")
    if recommendation_id is not None:
        existing = (
            db.query(ForwardTestCall)
            .filter(ForwardTestCall.recommendation_id == recommendation_id)
            .first()
        )
        if existing is not None:
            return existing

    call = ForwardTestCall(
        user_id=user_id,
        recommendation_id=recommendation_id,
        symbol=result["symbol"].upper(),
        source=source,
        decision=decision,
        confidence=float(confidence),
        price_at_call=float(price),
        call_at=datetime.now(timezone.utc),
        price_bar_at=_as_utc(price_bar_at),
        mode="live",
    )
    db.add(call)
    db.commit()
    db.refresh(call)
    return call


def _directional_result(decision: str, asset_return_pct: float) -> tuple[float | None, bool | None]:
    if decision == "BUY":
        return asset_return_pct, asset_return_pct > 0
    if decision in BEARISH_DECISIONS:
        return -asset_return_pct, asset_return_pct < 0
    return None, None


def _eligible_future_bars(call: ForwardTestCall, bars: list[Bar], today_utc) -> list[Bar]:
    baseline_at = _as_utc(call.price_bar_at)
    return [
        bar
        for bar in sorted(bars, key=lambda item: _as_utc(item.timestamp))
        if _as_utc(bar.timestamp) > baseline_at and _as_utc(bar.timestamp).date() < today_utc
    ]


def score_due_forward_test_calls(db: Session, now: datetime | None = None) -> dict:
    current_time = _as_utc(now or datetime.now(timezone.utc))
    calls = (
        db.query(ForwardTestCall)
        .filter(ForwardTestCall.mode == "live")
        .order_by(ForwardTestCall.call_at.asc())
        .all()
    )
    if not calls:
        return {"calls_scored": 0, "outcomes_created": 0, "groups_failed": 0}

    call_ids = [call.id for call in calls]
    existing_outcomes = (
        db.query(ForwardTestOutcome.call_id, ForwardTestOutcome.horizon_days)
        .filter(ForwardTestOutcome.call_id.in_(call_ids))
        .all()
    )
    scored = {(call_id, horizon) for call_id, horizon in existing_outcomes}
    calls_with_outcomes = {call_id for call_id, _ in scored}
    pending_by_group: dict[tuple[str, str], list[ForwardTestCall]] = defaultdict(list)

    for call in calls:
        if any((call.id, horizon) not in scored for horizon in HORIZONS):
            pending_by_group[(call.user_id, call.symbol)].append(call)

    outcomes_created = 0
    groups_failed = 0

    for (user_id, symbol), group_calls in pending_by_group.items():
        try:
            start_at = min(_as_utc(call.price_bar_at) for call in group_calls)
            provider = build_provider_for_user(db, user_id, symbol)
            bars = provider.get_bars_since(symbol, start_at)
            for call in group_calls:
                future_bars = _eligible_future_bars(call, bars, current_time.date())
                for horizon in HORIZONS:
                    if (call.id, horizon) in scored or len(future_bars) < horizon:
                        continue
                    outcome_bar = future_bars[horizon - 1]
                    asset_return_pct = (
                        (outcome_bar.close - call.price_at_call) / call.price_at_call * 100
                    )
                    signal_return_pct, direction_correct = _directional_result(
                        call.decision,
                        asset_return_pct,
                    )
                    alpha_vs_buy_hold_pct = (
                        signal_return_pct - asset_return_pct
                        if signal_return_pct is not None
                        else None
                    )
                    db.add(
                        ForwardTestOutcome(
                            call_id=call.id,
                            horizon_days=horizon,
                            outcome_bar_at=_as_utc(outcome_bar.timestamp),
                            outcome_price=outcome_bar.close,
                            asset_return_pct=asset_return_pct,
                            signal_return_pct=signal_return_pct,
                            buy_hold_return_pct=asset_return_pct,
                            alpha_vs_buy_hold_pct=alpha_vs_buy_hold_pct,
                            direction_correct=direction_correct,
                            scored_at=current_time,
                        )
                    )
                    outcomes_created += 1
                    calls_with_outcomes.add(call.id)
            db.commit()
        except Exception:
            db.rollback()
            groups_failed += 1
            logger.exception("Failed to score forward-test calls for %s", symbol)

    logger.info(
        "Scored %s forward-test outcomes across %s symbol groups",
        outcomes_created,
        len(pending_by_group) - groups_failed,
    )
    return {
        "calls_scored": len(calls_with_outcomes),
        "outcomes_created": outcomes_created,
        "groups_failed": groups_failed,
    }


def list_forward_test_calls(db: Session, user_id: str, limit: int = 100) -> list[dict]:
    calls = (
        db.query(ForwardTestCall)
        .filter(ForwardTestCall.user_id == user_id)
        .order_by(ForwardTestCall.call_at.desc())
        .limit(limit)
        .all()
    )
    if not calls:
        return []

    outcomes = (
        db.query(ForwardTestOutcome)
        .filter(ForwardTestOutcome.call_id.in_([call.id for call in calls]))
        .order_by(ForwardTestOutcome.horizon_days.asc())
        .all()
    )
    outcomes_by_call: dict[str, list[ForwardTestOutcome]] = defaultdict(list)
    for outcome in outcomes:
        outcomes_by_call[outcome.call_id].append(outcome)

    return [
        {
            "id": call.id,
            "recommendation_id": call.recommendation_id,
            "symbol": call.symbol,
            "source": call.source,
            "decision": call.decision,
            "confidence": call.confidence,
            "price_at_call": call.price_at_call,
            "call_at": call.call_at,
            "outcomes": [
                {
                    "horizon_days": outcome.horizon_days,
                    "outcome_bar_at": outcome.outcome_bar_at,
                    "outcome_price": outcome.outcome_price,
                    "asset_return_pct": outcome.asset_return_pct,
                    "signal_return_pct": outcome.signal_return_pct,
                    "buy_hold_return_pct": outcome.buy_hold_return_pct,
                    "alpha_vs_buy_hold_pct": outcome.alpha_vs_buy_hold_pct,
                    "direction_correct": outcome.direction_correct,
                    "scored_at": outcome.scored_at,
                }
                for outcome in outcomes_by_call.get(call.id, [])
            ],
        }
        for call in calls
    ]

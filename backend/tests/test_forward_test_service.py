from datetime import datetime, time, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import services.forward_test_service as forward_test_service
from db.models import ForwardTestCall, ForwardTestOutcome, User
from db.session import Base
from graph.providers import Bar


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    user = User(
        email="forward-test@example.com",
        hashed_password="hashed",
        first_name="Forward",
        last_name="Test",
        country="US",
    )
    session.add(user)
    session.commit()
    yield session, user
    session.close()
    Base.metadata.drop_all(engine)
    engine.dispose()


def _daily_bars(start: datetime, count: int, current_date: datetime) -> list[Bar]:
    bars = []
    day = start.date() + timedelta(days=1)
    while len(bars) < count:
        if day.weekday() < 5:
            close = 101.0 + len(bars)
            bars.append(
                Bar(
                    timestamp=datetime.combine(day, time.min, tzinfo=timezone.utc),
                    open=close,
                    high=close,
                    low=close,
                    close=close,
                    volume=1.0,
                )
            )
        day += timedelta(days=1)
    bars.append(
        Bar(
            timestamp=datetime.combine(current_date.date(), time.min, tzinfo=timezone.utc),
            open=150.0,
            high=150.0,
            low=150.0,
            close=150.0,
            volume=1.0,
        )
    )
    return bars


def test_record_forward_test_call_persists_final_call(db_session):
    db, user = db_session
    call_at = datetime(2026, 10, 1, tzinfo=timezone.utc)
    result = {
        "mode": "live",
        "symbol": "aapl",
        "decision": "HOLD",
        "confidence": 0.62,
        "price_at_call": 100.0,
        "price_at_call_timestamp": call_at,
        "recommendation_id": None,
    }

    call = forward_test_service.record_forward_test_call(db, user.id, result, "analyze")

    assert call is not None
    assert call.symbol == "AAPL"
    assert call.decision == "HOLD"
    assert call.price_at_call == 100.0
    assert forward_test_service._as_utc(call.price_bar_at) == call_at
    assert db.query(ForwardTestCall).count() == 1


def test_scoring_records_horizons_and_keeps_hold_out_of_hit_rate(db_session, monkeypatch):
    db, user = db_session
    baseline_at = datetime(2026, 10, 1, tzinfo=timezone.utc)
    now = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
    calls = [
        ForwardTestCall(
            user_id=user.id,
            symbol="AAPL",
            source="analyze",
            decision=decision,
            confidence=0.7,
            price_at_call=100.0,
            call_at=baseline_at,
            price_bar_at=baseline_at,
            mode="live",
        )
        for decision in ("BUY", "AVOID", "HOLD")
    ]
    db.add_all(calls)
    db.commit()
    bars = _daily_bars(baseline_at, 20, now)

    class Provider:
        def get_bars_since(self, symbol: str, start: datetime) -> list[Bar]:
            return bars

    monkeypatch.setattr(
        forward_test_service,
        "build_provider_for_user",
        lambda db, user_id, symbol: Provider(),
    )

    summary = forward_test_service.score_due_forward_test_calls(db, now)

    assert summary == {"calls_scored": 3, "outcomes_created": 9, "groups_failed": 0}
    outcomes = db.query(ForwardTestOutcome).all()
    assert len(outcomes) == 9

    buy_call = next(call for call in calls if call.decision == "BUY")
    hold_call = next(call for call in calls if call.decision == "HOLD")
    buy_one_day = next(
        outcome
        for outcome in outcomes
        if outcome.call_id == buy_call.id and outcome.horizon_days == 1
    )
    hold_one_day = next(
        outcome
        for outcome in outcomes
        if outcome.call_id == hold_call.id and outcome.horizon_days == 1
    )

    assert buy_one_day.asset_return_pct == pytest.approx(1.0)
    assert buy_one_day.buy_hold_return_pct == pytest.approx(1.0)
    assert buy_one_day.direction_correct is True
    assert hold_one_day.asset_return_pct == pytest.approx(1.0)
    assert hold_one_day.signal_return_pct is None
    assert hold_one_day.direction_correct is None

    repeated = forward_test_service.score_due_forward_test_calls(db, now)
    assert repeated["outcomes_created"] == 0
    assert db.query(ForwardTestOutcome).count() == 9


def test_bearish_direction_scores_price_falls_as_correct():
    signal_return, direction_correct = forward_test_service._directional_result("AVOID", -2.5)

    assert signal_return == 2.5
    assert direction_correct is True

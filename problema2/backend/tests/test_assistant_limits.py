"""The assistant's gate: quotas, one question at a time per session, call slots and the daily budget."""

import threading
import time
from datetime import date

import pytest

from app.services.assistant import limits
from app.services.assistant.limits import AssistantGate, RateLimiter, Refused, SpendMeter


class Clock:
    """A clock the test moves by hand."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def make_gate(
    clock: Clock | None = None,
    budget: float = 1.0,
    per_minute: int = 3,
    per_day: int = 5,
    server_per_minute: int = 10,
    slots: int = 2,
    queue_wait: float = 0.01,
) -> AssistantGate:
    tick = clock or Clock()
    return AssistantGate(
        spend=SpendMeter(budget),
        session_minute=RateLimiter(per_minute, 60, clock=tick),
        session_day=RateLimiter(per_day, 24 * 3600, clock=tick),
        server_minute=RateLimiter(server_per_minute, 60, clock=tick),
        max_concurrent=slots,
        queue_wait_seconds=queue_wait,
    )


def ask(gate: AssistantGate, session: str) -> None:
    with gate.admit(session):
        pass


def test_quota_window_slides_and_says_how_long_to_wait():
    """Hits older than the window stop counting; until then the wait is what is left of it."""
    clock = Clock()
    limiter = RateLimiter(limit=2, window=60, clock=clock)
    assert limiter.allow("a") and limiter.allow("a")
    assert not limiter.allow("a")
    clock.now = 45.0
    assert limiter.wait_seconds("a") == pytest.approx(15.0)
    assert limiter.wait_seconds("b") == 0.0
    clock.now = 61.0
    assert limiter.allow("a")


def test_keys_without_hits_leave_the_table():
    """A visitor who stopped asking is forgotten once their hits expire, even without returning."""
    clock = Clock()
    limiter = RateLimiter(limit=2, window=60, clock=clock)
    limiter.record("ghost")
    clock.now = 61.0
    assert limiter.wait_seconds("other") == 0.0
    assert "ghost" not in limiter.hits


def test_spending_starts_again_each_day():
    """The meter sums the day's costs and resets when the date changes."""
    day = [date(2026, 12, 1)]
    meter = SpendMeter(budget_usd=0.05, today=lambda: day[0])
    meter.add(0.03)
    assert not meter.exhausted()
    meter.add(0.03)
    assert meter.exhausted()
    day[0] = date(2026, 12, 2)
    assert meter.spent_today() == 0.0
    assert not meter.exhausted()


def test_session_quota_refuses_with_a_wait_and_leaves_others_alone():
    """Past its per-minute quota a session gets 429 with a retry time; another session still asks."""
    gate = make_gate(per_minute=2)
    ask(gate, "a")
    ask(gate, "a")
    with pytest.raises(Refused) as refused:
        ask(gate, "a")
    assert refused.value.status == 429
    assert 1 <= refused.value.retry_after <= 60
    ask(gate, "b")


def test_daily_quota_outlasts_the_minute():
    """The per-day quota still refuses after the minute window has passed."""
    clock = Clock()
    gate = make_gate(clock, per_minute=10, per_day=2)
    ask(gate, "a")
    ask(gate, "a")
    clock.now = 3600.0
    with pytest.raises(Refused) as refused:
        ask(gate, "a")
    assert refused.value.status == 429


def test_server_quota_caps_every_session_together():
    """Many sessions together cannot pass the server-wide quota."""
    gate = make_gate(server_per_minute=3)
    for session in ("a", "b", "c"):
        ask(gate, session)
    with pytest.raises(Refused) as refused:
        ask(gate, "d")
    assert refused.value.status == 429


def test_one_question_at_a_time_per_session():
    """While a session's question runs, its next one gets 409; another session is not blocked."""
    gate = make_gate()
    with gate.admit("a"):
        with pytest.raises(Refused) as refused:
            ask(gate, "a")
        assert refused.value.status == 409
        ask(gate, "b")
    ask(gate, "a")


def test_busy_slots_refuse_without_charging_the_quota():
    """When every slot stays taken past the wait the question gets 503, and costs no quota."""
    gate = make_gate(slots=1, per_minute=1)
    with gate.admit("a"):
        with pytest.raises(Refused) as refused:
            ask(gate, "b")
        assert refused.value.status == 503
        assert refused.value.detail == limits.BUSY
    ask(gate, "b")


def test_a_question_waits_for_a_slot_that_frees_up():
    """A slot freed within the wait lets the queued question through."""
    gate = make_gate(slots=1, queue_wait=5.0)
    holding = threading.Event()

    def hold() -> None:
        with gate.admit("a"):
            holding.set()
            time.sleep(0.2)

    worker = threading.Thread(target=hold)
    worker.start()
    holding.wait()
    started = time.monotonic()
    ask(gate, "b")
    worker.join()
    assert time.monotonic() - started < 5.0


def test_spent_budget_stops_every_session_until_midnight():
    """Once the day's budget is spent every question gets 503 with a wait until the next day."""
    gate = make_gate(budget=0.10)
    gate.spend.add(0.10)
    with pytest.raises(Refused) as refused:
        ask(gate, "a")
    assert refused.value.status == 503
    assert refused.value.detail == limits.BUDGET_SPENT
    assert 1 <= refused.value.retry_after <= 24 * 3600


def test_refused_questions_are_not_counted():
    """A question turned away by a quota does not use up more of it."""
    clock = Clock()
    gate = make_gate(clock, per_minute=1, per_day=2)
    ask(gate, "a")
    for _ in range(5):
        with pytest.raises(Refused):
            ask(gate, "a")
    clock.now = 61.0
    ask(gate, "a")

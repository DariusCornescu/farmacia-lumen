"""Limits on the assistant, so one visitor cannot run up the bill or crowd out the others.

Every question starts a model process that costs money and takes seconds. The gate below
decides, before that process starts, whether a question may run:

- one question at a time per session, so a single browser cannot hold every call slot;
- a quota per session (per minute and per day) and one for the whole server (per minute);
- a daily spending cap for the whole server;
- a small number of calls at once, with a short wait for a free slot before giving up.

Quotas are only charged when a call actually starts: a refused or queued-out question costs
the visitor nothing. State lives in memory, which is enough for one server process.
"""

import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import date, datetime, timedelta

from app.config import ASSISTANT_DAILY_BUDGET_USD

SESSION_QUESTIONS_PER_MINUTE = 10
SESSION_QUESTIONS_PER_DAY = 60
SERVER_QUESTIONS_PER_MINUTE = 30
MAX_CONCURRENT_CALLS = 2
QUEUE_WAIT_SECONDS = 10.0
BUSY_RETRY_SECONDS = 5

# The detail sent with each refusal. The frontend picks its message by status, and by this
# text where two refusals share a status.
IN_PROGRESS = "a question from this session is still being answered"
TOO_MANY = "too many questions, try again later"
BUSY = "the assistant is busy, try again shortly"
BUDGET_SPENT = "the assistant's daily budget is spent"


class Refused(Exception):
    """A question the gate turned away, with the HTTP status and when to try again."""

    def __init__(self, status: int, detail: str, retry_after: int) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail
        self.retry_after = retry_after


class RateLimiter:
    """Allows up to `limit` hits per key in any `window` seconds."""

    def __init__(self, limit: int, window: float, clock: Callable[[], float] = time.monotonic) -> None:
        self.limit = limit
        self.window = window
        self.clock = clock
        self.hits: dict[str, deque[float]] = defaultdict(deque)
        self.lock = threading.Lock()
        self._last_sweep = clock()

    def wait_seconds(self, key: str) -> float:
        """0 when the key may hit now, otherwise the seconds until its oldest hit expires."""
        with self.lock:
            now = self.clock()
            self._maybe_sweep(now)
            hits = self._prune(key, now)
            if len(hits) < self.limit:
                return 0.0
            return max(0.0, self.window - (now - hits[0]))

    def record(self, key: str) -> None:
        """Count a hit for the key."""
        with self.lock:
            now = self.clock()
            self._maybe_sweep(now)
            self._prune(key, now)
            self.hits[key].append(now)

    def allow(self, key: str) -> bool:
        """Record a hit for the key and say whether it was within the quota."""
        with self.lock:
            now = self.clock()
            self._maybe_sweep(now)
            if len(self._prune(key, now)) >= self.limit:
                return False
            self.hits[key].append(now)
            return True

    def reset(self) -> None:
        """Forget every hit."""
        with self.lock:
            self.hits.clear()
            self._last_sweep = self.clock()

    def _maybe_sweep(self, now: float) -> None:
        """Evict expired entries for all keys periodically so one-off visitors never leak memory."""
        if now - self._last_sweep < self.window and len(self.hits) <= 256:
            return
        for existing in list(self.hits):
            self._prune(existing, now)
        self._last_sweep = now

    def _prune(self, key: str, now: float) -> deque[float]:
        """Drop the key's expired hits. A key left without hits is removed from the table,
        so the table does not grow with every visitor who ever asked."""
        hits = self.hits.get(key)
        if hits is None:
            return deque()
        while hits and now - hits[0] >= self.window:
            hits.popleft()
        if not hits:
            del self.hits[key]
        return hits


class SpendMeter:
    """What the assistant has spent today, in USD. Starts again at zero each calendar day."""

    def __init__(self, budget_usd: float, today: Callable[[], date] = date.today) -> None:
        self.budget_usd = budget_usd
        self.today = today
        self.day = today()
        self.spent_usd = 0.0
        self.lock = threading.Lock()

    def add(self, cost_usd: float) -> float:
        """Add a call's cost and return the total spent today."""
        with self.lock:
            self._roll_over()
            self.spent_usd += max(0.0, cost_usd)
            return self.spent_usd

    def spent_today(self) -> float:
        with self.lock:
            self._roll_over()
            return self.spent_usd

    def exhausted(self) -> bool:
        return self.spent_today() >= self.budget_usd

    def reset(self) -> None:
        with self.lock:
            self.day = self.today()
            self.spent_usd = 0.0

    def _roll_over(self) -> None:
        if self.today() != self.day:
            self.day = self.today()
            self.spent_usd = 0.0


def seconds_until_midnight(now: Callable[[], datetime] = datetime.now) -> int:
    moment = now()
    midnight = datetime.combine(moment.date() + timedelta(days=1), datetime.min.time())
    return max(1, int((midnight - moment).total_seconds()))


class AssistantGate:
    """Decides whether a session's question may start a model call, and holds its slot."""

    def __init__(
        self,
        spend: SpendMeter,
        session_minute: RateLimiter,
        session_day: RateLimiter,
        server_minute: RateLimiter,
        max_concurrent: int = MAX_CONCURRENT_CALLS,
        queue_wait_seconds: float = QUEUE_WAIT_SECONDS,
    ) -> None:
        self.spend = spend
        self.session_minute = session_minute
        self.session_day = session_day
        self.server_minute = server_minute
        self.queue_wait_seconds = queue_wait_seconds
        self.slots = threading.BoundedSemaphore(max_concurrent)
        self.in_flight: set[str] = set()
        self.lock = threading.Lock()

    @contextmanager
    def admit(self, session: str) -> Iterator[None]:
        """Hold a call slot for the session's question, or raise Refused.

        The checks run before the wait for a slot, so a question that would be refused anyway
        does not queue, and again once a slot is free, when the quotas are charged.
        """
        self._check(session)
        with self.lock:
            if session in self.in_flight:
                raise Refused(409, IN_PROGRESS, BUSY_RETRY_SECONDS)
            self.in_flight.add(session)
        try:
            if not self.slots.acquire(timeout=self.queue_wait_seconds):
                raise Refused(503, BUSY, BUSY_RETRY_SECONDS)
            try:
                with self.lock:
                    self._check(session)
                    for limiter, key in self._quotas(session):
                        limiter.record(key)
                yield
            finally:
                self.slots.release()
        finally:
            with self.lock:
                self.in_flight.discard(session)

    def reset(self) -> None:
        """Forget every hit and every cent spent. Used by the tests."""
        for limiter in (self.session_minute, self.session_day, self.server_minute):
            limiter.reset()
        self.spend.reset()
        with self.lock:
            self.in_flight.clear()

    def _check(self, session: str) -> None:
        if self.spend.exhausted():
            raise Refused(503, BUDGET_SPENT, seconds_until_midnight())
        wait = max(limiter.wait_seconds(key) for limiter, key in self._quotas(session))
        if wait > 0:
            raise Refused(429, TOO_MANY, max(1, round(wait)))

    def _quotas(self, session: str) -> list[tuple[RateLimiter, str]]:
        return [(self.session_minute, session), (self.session_day, session), (self.server_minute, "*")]


gate = AssistantGate(
    spend=SpendMeter(ASSISTANT_DAILY_BUDGET_USD),
    session_minute=RateLimiter(SESSION_QUESTIONS_PER_MINUTE, 60),
    session_day=RateLimiter(SESSION_QUESTIONS_PER_DAY, 24 * 60 * 60),
    server_minute=RateLimiter(SERVER_QUESTIONS_PER_MINUTE, 60),
)

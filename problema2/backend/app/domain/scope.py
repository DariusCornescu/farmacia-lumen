"""Stores and the scope of a request: the whole country, one county or one store."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from app.config import DATA_START
from app.domain.periods import month_bounds, year_before
from app.domain.rules import slugify


class UnknownScopeError(LookupError):
    """Raised when a county or store slug does not exist."""


@dataclass(frozen=True)
class Store:
    id: int
    slug: str
    name: str
    city: str
    county: str
    county_slug: str
    address: str | None
    lat: float | None
    lon: float | None
    sqm: int | None
    staff: int | None
    opened: date
    closed: date | None

    def is_open_on(self, day: date) -> bool:
        """True when the store was operating on `day`."""
        return self.opened <= day and (self.closed is None or day <= self.closed)

    def is_open_in(self, month: str) -> bool:
        """True when the store was open for at least part of the month."""
        first_day, last_day = month_bounds(month)
        if self.opened > last_day:
            return False
        return self.closed is None or self.closed >= first_day

    def open_days_in(self, months: tuple[str, ...]) -> int:
        """Calendar days the store was open between the first and the last of the months."""
        if not months:
            return 0
        first_day, last_day = month_bounds(months[0])[0], month_bounds(months[-1])[1]
        start = max(first_day, self.opened)
        end = min(last_day, self.closed) if self.closed is not None else last_day
        return max((end - start).days + 1, 0)

    def is_comparable_in(self, month: str) -> bool:
        """True when the store was open both in this month and in the same month a year earlier."""
        return self.is_open_in(month) and self.is_open_in(year_before(month))

    @property
    def status(self) -> str:
        """'closed', 'new' (opened inside the data range) or 'open'."""
        if self.closed is not None:
            return "closed"
        if self.opened >= DATA_START:
            return "new"
        return "open"


@dataclass(frozen=True)
class Scope:
    level: str  # 'country' | 'county' | 'store'
    stores: tuple[Store, ...]
    county: str | None = None
    county_slug: str | None = None
    store: Store | None = None

    @property
    def store_ids(self) -> tuple[int, ...]:
        return tuple(s.id for s in self.stores)


def resolve_scope(stores: list[Store], county_slug: str | None, store_slug: str | None) -> Scope:
    """Pick the narrowest scope the slugs describe. A store slug wins over a county slug."""
    if store_slug:
        store = next((s for s in stores if s.slug == store_slug), None)
        if store is None or (county_slug and store.county_slug != county_slug):
            raise UnknownScopeError(f"unknown store '{store_slug}'")
        return Scope("store", (store,), store.county, store.county_slug, store)
    if county_slug:
        in_county = tuple(s for s in stores if s.county_slug == county_slug)
        if not in_county:
            raise UnknownScopeError(f"unknown county '{county_slug}'")
        return Scope("county", in_county, in_county[0].county, county_slug)
    return Scope("country", tuple(stores))


def scope_closed_days(stores: Iterable[Store], first_day: date, last_day: date) -> set[date]:
    """Days in [first_day, last_day] when none of `stores` was open."""
    store_list = tuple(stores)
    if not store_list or last_day < first_day:
        return set()
    closed: set[date] = set()
    day = first_day
    while day <= last_day:
        if not any(store.is_open_on(day) for store in store_list):
            closed.add(day)
        day += timedelta(days=1)
    return closed


def comparable_stores_for(stores: tuple[Store, ...], first_day: date, last_day: date) -> tuple[Store, ...]:
    """Stores open across the full [first_day, last_day] span, or all `stores` if none span it."""
    if len(stores) <= 1:
        return stores
    comparable = tuple(
        store
        for store in stores
        if store.opened <= first_day and (store.closed is None or store.closed >= last_day)
    )
    return comparable or stores


def short_store_name(full_name: str) -> str:
    """'Farmacia Lumen Cluj Mărăști' -> 'Cluj Mărăști'."""
    return full_name.removeprefix("Farmacia Lumen ").strip()


def make_store_slug(full_name: str) -> str:
    return slugify(short_store_name(full_name))

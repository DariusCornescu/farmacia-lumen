"""Customers page, second part: inactive members, receipts with and without a card, enrolments.

Members belong to the county in their profile; card use is measured on the receipts of the stores
of the scope. Inactivity is measured at the end of the data and ignores the period.
"""

import sqlite3
from collections import defaultdict
from datetime import date, timedelta

from app.config import DATA_END
from app.domain.periods import Period
from app.domain.rules import AGE_GROUP_LABELS, age_group, growth_pct, pct
from app.domain.scope import Scope, Store
from app.repositories import customers as customers_repo
from app.schemas import (
    CardMonthShare,
    CardSplit,
    CardStoreShare,
    Enrollments,
    InactiveGroup,
    InactiveMembers,
    NamedRef,
)
from app.services.common import period_info
from app.services.customers import UNKNOWN_LABEL, county_ref

INACTIVE_DAYS = 90
CLOSED_NOTE = "farmacia din județ s-a închis"


def closed_counties(stores: tuple[Store, ...]) -> set[str]:
    """Counties where every store has closed."""
    by_county: dict[str, list[Store]] = defaultdict(list)
    for store in stores:
        by_county[store.county].append(store)
    return {county for county, members in by_county.items() if all(s.closed is not None for s in members)}


def group_rows(counts: dict[str, list[int]], labels: list[str], notes: dict[str, str]) -> list[InactiveGroup]:
    """counts: label -> [inactive, members]."""
    return [
        InactiveGroup(
            label=label,
            inactive=counts[label][0],
            members=counts[label][1],
            inactive_pct=pct(counts[label][0], counts[label][1]),
            note=notes.get(label),
        )
        for label in labels
        if counts[label][1]
    ]


def inactive_members(conn: sqlite3.Connection, scope: Scope, network: list[Store]) -> InactiveMembers:
    cutoff = DATA_END - timedelta(days=INACTIVE_DAYS)
    members = customers_repo.member_visits(conn, scope.county)
    closed = closed_counties(tuple(network))

    by_age: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    by_county: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    inactive = one_visit = 0
    open_inactive = open_members = 0
    for member in members:
        is_inactive = date.fromisoformat(member.last_day) < cutoff
        inactive += is_inactive
        one_visit += is_inactive and member.visits == 1
        for counter in (by_age[age_group(member.birth_year) or UNKNOWN_LABEL], by_county[member.county]):
            counter[0] += is_inactive
            counter[1] += 1
        if member.county not in closed:
            open_inactive += is_inactive
            open_members += 1

    county_rows = []
    if scope.county is None:
        notes = {county: CLOSED_NOTE for county in closed}
        county_rows = group_rows(by_county, sorted(by_county), notes)
        county_rows.sort(key=lambda row: -(row.inactive_pct or 0))
    closed_here = sorted(closed & set(by_county))
    return InactiveMembers(
        county=county_ref(scope),
        as_of=DATA_END.isoformat(),
        cutoff=cutoff.isoformat(),
        inactive_days=INACTIVE_DAYS,
        members_with_purchase=len(members),
        never_bought=customers_repo.members_without_purchase(conn, scope.county),
        inactive=inactive,
        inactive_pct=pct(inactive, len(members)),
        inactive_one_visit=one_visit,
        inactive_pct_open_counties=pct(open_inactive, open_members)
        if closed_here and scope.county is None
        else None,
        closed_counties=closed_here,
        by_age=group_rows(by_age, [*AGE_GROUP_LABELS, UNKNOWN_LABEL], {}),
        by_county=county_rows,
    )


def share_with_card(rows: list[customers_repo.CardMonth]) -> float | None:
    with_card = sum(row.value for row in rows if row.has_card)
    return pct(with_card, sum(row.value for row in rows))


def card_split(conn: sqlite3.Connection, scope: Scope, period: Period) -> CardSplit:
    receipts = customers_repo.card_receipts(conn, scope.store_ids, period.months)
    revenue = customers_repo.card_revenue(conn, scope.store_ids, period.months)

    def basket(has_card: bool) -> float | None:
        count = sum(row.value for row in receipts if row.has_card == has_card)
        value = sum(row.value for row in revenue if row.has_card == has_card)
        return round(value / count, 2) if count else None

    stores = {store.id: store for store in scope.stores}
    by_store = []
    for store_id in sorted({row.store_id for row in receipts}):
        mine = [row for row in receipts if row.store_id == store_id]
        store = stores[store_id]
        by_store.append(
            CardStoreShare(
                store=NamedRef(slug=store.slug, name=store.name),
                receipts=int(sum(row.value for row in mine)),
                receipts_pct=share_with_card(mine),
            )
        )
    # The stores where the fewest customers use a card first.
    by_store.sort(key=lambda row: row.receipts_pct or 0)
    return CardSplit(
        county=county_ref(scope),
        period=period_info(period),
        receipts_pct=share_with_card(receipts),
        revenue_pct=share_with_card(revenue),
        basket_card=basket(True),
        basket_without=basket(False),
        monthly=[
            CardMonthShare(
                month=month,
                receipts_pct=share_with_card([row for row in receipts if row.month == month]),
                revenue_pct=share_with_card([row for row in revenue if row.month == month]),
            )
            for month in period.months
        ],
        by_store=by_store,
    )


def enrollments(conn: sqlite3.Connection, scope: Scope, period: Period) -> Enrollments:
    previous_months = period.comparison_months or ()
    counts = customers_repo.enrollments_by_month(conn, (*period.months, *previous_months), scope.county)
    values = [counts.get(month, 0) for month in period.months]
    total = sum(values)
    if not period.has_comparison:
        return Enrollments(
            county=county_ref(scope),
            period=period_info(period),
            months=list(period.months),
            values=values,
            total=total,
            previous_total=None,
            change_pct=None,
        )
    previous = sum(counts.get(month, 0) for month in previous_months)
    return Enrollments(
        county=county_ref(scope),
        period=period_info(period),
        months=list(period.months),
        values=values,
        total=total,
        previous_total=previous,
        change_pct=growth_pct(total, previous),
    )

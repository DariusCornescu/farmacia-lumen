"""Customers page: loyalty members, age groups and what each group buys.

Member counts are as of the end of the data and ignore the period. Receipt-based figures
(card share, spend per age group) follow the selected period.
"""

import sqlite3
from collections import defaultdict

from app.domain.periods import Period
from app.domain.rules import AGE_GROUP_LABELS, age_group, pct, slugify
from app.domain.scope import Scope, Store
from app.repositories import customers as customers_repo
from app.repositories import sales as sales_repo
from app.repositories.products import main_categories
from app.schemas import (
    AgeByCounty,
    AgeCategoryMix,
    AgeGroupRow,
    AgeGroups,
    AgeMixInsight,
    AgeMixRow,
    CountyAgeRow,
    CustomerSummary,
    NamedRef,
)
from app.services.common import period_info

UNKNOWN_LABEL = "necunoscut"


def county_ref(scope: Scope) -> NamedRef | None:
    return NamedRef(slug=scope.county_slug, name=scope.county) if scope.county_slug else None


def members_by_group(counts: list[customers_repo.BirthYearCount]) -> dict[str | None, int]:
    """Members per age group label; the None key holds members with an unknown age."""
    grouped: dict[str | None, int] = defaultdict(int)
    for row in counts:
        grouped[age_group(row.birth_year)] += row.members
    return grouped


def customer_summary(conn: sqlite3.Connection, scope: Scope, period: Period) -> CustomerSummary:
    grouped = members_by_group(customers_repo.birth_year_counts(conn, scope.county))
    with_card, total = sales_repo.card_receipt_counts(conn, scope.store_ids, period.months)
    return CustomerSummary(
        county=county_ref(scope),
        period=period_info(period),
        members=sum(grouped.values()),
        never_bought=customers_repo.members_without_purchase(conn, scope.county),
        card_receipt_share_pct=pct(with_card, total),
        unknown_age=grouped.get(None, 0),
    )


def age_groups(conn: sqlite3.Connection, scope: Scope) -> AgeGroups:
    grouped = members_by_group(customers_repo.birth_year_counts(conn, scope.county))
    members = sum(grouped.values())
    unknown = grouped.get(None, 0)
    known = members - unknown
    rows = [
        AgeGroupRow(
            label=label,
            members=grouped.get(label, 0),
            pct_of_known=pct(grouped.get(label, 0), known),
            pct_of_all=pct(grouped.get(label, 0), members),
        )
        for label in AGE_GROUP_LABELS
    ]
    unknown_row = AgeGroupRow(
        label=UNKNOWN_LABEL, members=unknown, pct_of_known=None, pct_of_all=pct(unknown, members)
    )
    return AgeGroups(county=county_ref(scope), members=members, known=known, groups=rows, unknown=unknown_row)


def age_category_mix(conn: sqlite3.Connection, scope: Scope, period: Period) -> AgeCategoryMix:
    """For each age group, the share of its spend that goes to each main category."""
    categories = main_categories(conn)
    spend: dict[str, dict[int, float]] = {label: defaultdict(float) for label in AGE_GROUP_LABELS}
    for row in customers_repo.spend_by_birth_year(conn, period.months, scope.county):
        label = age_group(row.birth_year)
        if label is not None:
            spend[label][row.category_id] += row.revenue

    rows = []
    for label in AGE_GROUP_LABELS:
        group_total = sum(spend[label].values())
        shares = [pct(spend[label].get(category.id, 0.0), group_total) for category in categories]
        rows.append(AgeMixRow(group=label, revenue=round(group_total, 2), shares=shares))
    refs = [NamedRef(slug=c.slug, name=c.name) for c in categories]
    return AgeCategoryMix(
        county=county_ref(scope),
        period=period_info(period),
        categories=refs,
        rows=rows,
        insight=most_divisive_category(refs, rows),
    )


def most_divisive_category(categories: list[NamedRef], rows: list[AgeMixRow]) -> AgeMixInsight | None:
    """The category with the widest gap between the age group that buys it most and least."""
    best: AgeMixInsight | None = None
    for index, category in enumerate(categories):
        shares = [(row.shares[index], row.group) for row in rows if row.shares[index] is not None]
        if len(shares) < 2:
            continue
        (high_pct, high_group), (low_pct, low_group) = max(shares), min(shares)
        spread = round(high_pct - low_pct, 1)
        if best is None or spread > best.spread_pp:
            best = AgeMixInsight(
                category=category,
                highest_group=high_group,
                highest_pct=high_pct,
                lowest_group=low_group,
                lowest_pct=low_pct,
                spread_pp=spread,
            )
    return best


def known_age_shares(grouped: dict[str | None, int]) -> list[float | None]:
    """Unrounded share of members with a known age in each age group, in percent."""
    known = sum(grouped.values()) - grouped.get(None, 0)
    return [100 * grouped.get(label, 0) / known if known else None for label in AGE_GROUP_LABELS]


def points_above(share: float | None, reference: float | None) -> float | None:
    """Difference in percentage points, rounded like every other percentage."""
    if share is None or reference is None:
        return None
    return round(share - reference, 1)


def age_by_county(conn: sqlite3.Connection, stores: tuple[Store, ...]) -> AgeByCounty:
    """Share of each county's members (with a known age) in every age group, and its gap to the network."""
    county_names = sorted({store.county for store in stores})
    all_rows = customers_repo.birth_year_counts(conn)
    by_county: dict[str, list[customers_repo.BirthYearCount]] = defaultdict(list)
    for row in all_rows:
        by_county[row.county].append(row)
    network = known_age_shares(members_by_group(all_rows))

    rows = []
    for name in county_names:
        grouped = members_by_group(by_county.get(name, []))
        members = sum(grouped.values())
        unknown = grouped.get(None, 0)
        shares = [pct(grouped.get(label, 0), members - unknown) for label in AGE_GROUP_LABELS]
        county_shares = known_age_shares(grouped)
        diffs = [points_above(share, ref) for share, ref in zip(county_shares, network, strict=True)]
        rows.append(
            CountyAgeRow(
                slug=slugify(name), name=name, members=members, unknown=unknown, shares=shares, diff_pp=diffs
            )
        )
    network_shares = [None if share is None else round(share, 1) for share in network]
    return AgeByCounty(groups=list(AGE_GROUP_LABELS), network_shares=network_shares, rows=rows)

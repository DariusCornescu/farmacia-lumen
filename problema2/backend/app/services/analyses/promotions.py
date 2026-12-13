"""Promotions section: for each campaign of the period, sales and profit of its products against
the four weeks before it."""

import sqlite3
from datetime import date

from app.config import DATA_END, DATA_START
from app.domain import promotions as rules
from app.domain.periods import Period, month_bounds
from app.domain.scope import Scope, comparable_stores_for, scope_closed_days
from app.repositories import promotions as promotions_repo
from app.repositories.season import network_closed_days
from app.schemas import CampaignResult, MeasureChange, PromotionsAnalysis
from app.services.common import period_info, scope_info


def overlaps_period(campaign: promotions_repo.Campaign, period: Period) -> bool:
    first_day = month_bounds(period.months[0])[0]
    last_day = month_bounds(period.months[-1])[1]
    return campaign.start <= last_day and campaign.end >= first_day


def busy_days(campaign: promotions_repo.Campaign, others: list[promotions_repo.Campaign]) -> set[date]:
    """Days when one of the campaign's products was on another campaign."""
    mine = set(campaign.product_ids)
    busy: set[date] = set()
    for other in others:
        if other.id != campaign.id and mine & set(other.product_ids):
            busy.update(rules.days_between(other.start, other.end))
    return busy


def measure(actual: float, expected: float) -> MeasureChange:
    return MeasureChange(
        actual=round(actual, 2),
        expected=round(expected, 2),
        change_pct=rules.change_pct(actual, expected),
    )


def margin(figures: rules.DayFigures) -> float | None:
    return round(100 * figures.profit / figures.revenue, 1) if figures.revenue > 0 else None


def campaign_result(
    conn: sqlite3.Connection,
    scope: Scope,
    campaign: promotions_repo.Campaign,
    all_campaigns: list[promotions_repo.Campaign],
    closed: set[date],
) -> CampaignResult:
    busy = busy_days(campaign, all_campaigns)
    raw_baseline = rules.baseline_days(campaign.start, busy, closed, DATA_START)
    days = [day for day in rules.days_between(campaign.start, campaign.end) if day <= DATA_END]
    all_days = raw_baseline + days
    if all_days:
        active = comparable_stores_for(scope.stores, min(all_days), max(all_days))
        effective_closed = closed | scope_closed_days(active, min(all_days), max(all_days))
    else:
        active = scope.stores
        effective_closed = closed
    baseline = rules.baseline_days(campaign.start, busy, effective_closed, DATA_START)
    span = baseline + days
    sales = (
        promotions_repo.daily_sales(
            conn,
            tuple(store.id for store in active),
            campaign.product_ids,
            min(span),
            max(span),
        )
        if span
        else {}
    )
    comparison = rules.compare(sales, days, rules.weekday_means(sales, baseline), effective_closed)
    actual, expected = comparison.actual, comparison.expected
    return CampaignResult(
        name=campaign.name,
        kind=campaign.kind,
        value=campaign.value,
        start=campaign.start.isoformat(),
        end=campaign.end.isoformat(),
        products=len(campaign.product_ids),
        baseline_days=len(baseline),
        units=measure(actual.units, expected.units),
        revenue=measure(actual.revenue, expected.revenue),
        profit=measure(actual.profit, expected.profit),
        margin_pct=margin(actual),
        usual_margin_pct=margin(expected),
    )


def promotions_analysis(conn: sqlite3.Connection, scope: Scope, period: Period) -> PromotionsAnalysis:
    all_campaigns = promotions_repo.campaigns(conn)
    closed = network_closed_days(conn, DATA_START, DATA_END)
    in_period = [campaign for campaign in all_campaigns if overlaps_period(campaign, period)]
    return PromotionsAnalysis(
        scope=scope_info(scope),
        period=period_info(period),
        baseline_weeks=rules.BASELINE_WEEKS,
        campaigns=[campaign_result(conn, scope, c, all_campaigns, closed) for c in in_period],
    )

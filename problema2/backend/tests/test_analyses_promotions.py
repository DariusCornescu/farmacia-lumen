"""Promotions section. Campaigns are checked against sums computed straight from the sales lines."""

from collections import defaultdict
from datetime import date, timedelta
from statistics import mean

import pytest


def campaign(body: dict, name: str) -> dict:
    return next(c for c in body["campaigns"] if c["name"] == name)


def test_every_campaign_but_the_test_offer(get):
    body = get("/analyses/promotions", months=18)
    assert len(body["campaigns"]) == 12
    assert not any("TEST" in c["name"] for c in body["campaigns"])
    starts = [c["start"] for c in body["campaigns"]]
    assert starts == sorted(starts)


def test_only_campaigns_that_touch_the_period(get):
    names = [c["name"] for c in get("/analyses/promotions", months=3)["campaigns"]]
    assert names == ["Back to school: imunitate copii -15%", "Toamna cardio -10%"]


def test_black_friday_matches_the_sales_lines(get, raw):
    result = campaign(get("/analyses/promotions", months=18), "Black Friday -25% dermato")
    start, end = date(2025, 11, 21), date(2025, 11, 30)
    rows = raw.execute(
        """SELECT date(b.cand), SUM(v.valoare_fara_tva), SUM(v.profit) FROM vanzari v
           JOIN bonuri b ON b.id = v.id_bon
           WHERE v.id_produs IN (SELECT id_produs FROM oferte_produse WHERE id_oferta = 4)
             AND date(b.cand) BETWEEN ? AND ?
           GROUP BY 1""",
        ((start - timedelta(days=28)).isoformat(), end.isoformat()),
    ).fetchall()
    revenue = {date.fromisoformat(day): value for day, value, _profit in rows}
    profit = {date.fromisoformat(day): value for day, _value, value in rows}

    campaign_days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    assert result["revenue"]["actual"] == pytest.approx(
        sum(revenue.get(d, 0) for d in campaign_days), abs=0.01
    )
    assert result["profit"]["actual"] == pytest.approx(sum(profit.get(d, 0) for d in campaign_days), abs=0.01)

    # No closed day and no other campaign on these products in the four weeks before.
    baseline = [start - timedelta(days=i) for i in range(1, 29)]
    by_weekday = defaultdict(list)
    for day in baseline:
        by_weekday[day.weekday()].append(revenue.get(day, 0))
    expected = sum(mean(by_weekday[day.weekday()]) for day in campaign_days)
    assert result["revenue"]["expected"] == pytest.approx(expected, abs=0.01)
    assert result["baseline_days"] == 28


def test_a_discount_with_no_more_units_loses_revenue_and_profit(get):
    mothers = campaign(get("/analyses/promotions", months=18), "Luna mămicilor -15%")
    assert abs(mothers["units"]["change_pct"]) < 5
    assert mothers["revenue"]["change_pct"] < 0 and mothers["profit"]["change_pct"] < 0
    assert mothers["margin_pct"] < mothers["usual_margin_pct"]


def test_a_store_sells_less_than_the_network(get):
    network = campaign(get("/analyses/promotions", months=6), "Toamna cardio -10%")
    store = campaign(get("/analyses/promotions", months=6, store="titan"), "Toamna cardio -10%")
    assert 0 < store["revenue"]["actual"] < network["revenue"]["actual"]


def test_unopened_and_closed_store_days_do_not_bias_campaign_baselines(get):
    # Cluj Mărăști opened on 2026-03-16, halfway through Luna mămicilor (2026-03-02..29),
    # so it has no pre-campaign open baseline days.
    cm = campaign(get("/analyses/promotions", months=18, store="cluj-marasti"), "Luna mămicilor -15%")
    assert cm["baseline_days"] == 0
    assert cm["revenue"]["change_pct"] is None

    # Deva closed on 2026-06-30, before Toamna cardio (Oct 2026): zero actual and zero expected.
    deva = campaign(get("/analyses/promotions", months=6, store="deva"), "Toamna cardio -10%")
    assert deva["baseline_days"] == 0
    assert deva["revenue"]["actual"] == 0
    assert deva["revenue"]["expected"] == 0
    assert deva["revenue"]["change_pct"] is None

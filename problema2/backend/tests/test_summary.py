"""Headline indicators, checked against figures established in the data analysis."""

import pytest


def raw_revenue(raw, months: list[str], store_ids: list[int] | None = None) -> float:
    """Net revenue straight from the base tables."""
    month_marks = ", ".join("?" for _ in months)
    store_filter = f"AND b.id_magazin IN ({', '.join('?' for _ in store_ids)})" if store_ids else ""
    return raw.execute(
        f"""SELECT SUM(v.valoare_fara_tva) FROM vanzari v JOIN bonuri b ON b.id = v.id_bon
            WHERE substr(b.cand, 1, 7) IN ({month_marks}) {store_filter}""",
        (*months, *(store_ids or [])),
    ).fetchone()[0]


def test_full_range_totals_match_the_analysis(get):
    kpis = get("/summary", months=18)["kpis"]
    assert kpis["revenue"]["value"] == pytest.approx(47_680_504.42, abs=0.01)
    assert kpis["profit"]["value"] == pytest.approx(15_052_057.43, abs=0.01)
    assert kpis["profit"]["margin_pct"] == 31.6
    assert kpis["receipts"]["value"] == 459_959
    assert kpis["target"]["attainment_pct"] == 94.8
    assert kpis["target"]["status"] == "near"


def test_full_range_has_no_comparison(get):
    kpis = get("/summary", months=18)["kpis"]
    assert kpis["revenue"]["delta_pct"] is None
    assert kpis["comparison"] == {
        "available": False,
        "reason": "full_range",
        "comparable_stores": 0,
        "total_stores": 21,
    }


def test_revenue_includes_returns_as_negative_lines(get, raw):
    gross = raw.execute("SELECT SUM(valoare_fara_tva) FROM vanzari WHERE cantitate > 0").fetchone()[0]
    net = get("/summary", months=18)["kpis"]["revenue"]["value"]
    assert net < gross
    assert net == pytest.approx(raw_revenue(raw, get("/meta")["months"]), abs=0.01)


@pytest.mark.parametrize("months", [3, 6])
def test_period_revenue_matches_raw_sql(get, raw, months):
    body = get("/summary", months=months)
    assert len(body["period"]["months"]) == months
    assert body["kpis"]["revenue"]["value"] == pytest.approx(
        raw_revenue(raw, body["period"]["months"]), abs=0.01
    )


def test_six_month_growth_only_counts_comparable_stores(get, raw):
    """Cluj Mărăști (new) is left out; Deva counts only for May and June, while it was open."""
    body = get("/summary", months=6)
    comparison = body["kpis"]["comparison"]
    assert comparison["available"] is True
    assert (comparison["comparable_stores"], comparison["total_stores"]) == (20, 21)

    always_open = [i for i in range(1, 22) if i not in (16, 18)]
    current = raw_revenue(raw, body["period"]["months"], always_open) + raw_revenue(
        raw, ["2026-05", "2026-06"], [16]
    )
    previous = raw_revenue(raw, body["period"]["comparison_months"], always_open) + raw_revenue(
        raw, ["2025-05", "2025-06"], [16]
    )
    assert body["kpis"]["revenue"]["delta_pct"] == round(100 * (current / previous - 1), 1)


def test_new_store_has_no_comparison(get):
    kpis = get("/summary", months=6, store="cluj-marasti")["kpis"]
    assert kpis["revenue"]["value"] > 0
    assert kpis["revenue"]["delta_pct"] is None
    assert kpis["comparison"]["reason"] == "no_history"


def test_closed_store_has_no_figures_after_closing(get):
    body = get("/summary", months=3, county="hunedoara")
    assert body["kpis"]["revenue"]["value"] == 0
    assert body["kpis"]["target"]["status"] == "no_data"
    assert body["stores"][0]["status"] == "closed"


def test_target_attainment_uses_only_months_with_a_target(get):
    """Cluj Mărăști has targets for 8 months; its revenue outside them does not count."""
    target = get("/summary", months=18, store="cluj-marasti")["kpis"]["target"]
    assert target["attainment_pct"] == 94.4
    assert target["target"] == pytest.approx(target["revenue"] / 0.944, rel=0.01)


def test_weak_store_is_flagged_below_target(get):
    target = get("/summary", months=18, store="constanta-tomis-nord")["kpis"]["target"]
    assert target["attainment_pct"] == 77.9
    assert target["status"] == "below"


def test_country_level_ranks_every_county(get):
    counties = get("/summary", months=18)["counties"]
    assert len(counties) == 16
    assert counties[0]["slug"] == "bucuresti"
    assert counties[0]["bar_pct"] == 100.0
    values = [c["value"] for c in counties]
    assert values == sorted(values, reverse=True)


def test_county_level_lists_stores_and_card_members(get):
    body = get("/summary", months=18, county="cluj")
    assert body["scope"]["level"] == "county"
    assert {s["slug"] for s in body["stores"]} == {"cluj-centru", "cluj-marasti"}
    assert body["card_members"] == 2807
    assert len(body["stores"][0]["sparkline"]) == 18


def test_store_level_profile_and_labels(get):
    deva = get("/summary", months=18, store="deva")["store"]
    assert deva["label"] == {"kind": "closed", "date": "2026-06-30"}
    assert (deva["sqm"], deva["staff"]) == (70, 3)
    marasti = get("/summary", months=18, store="cluj-marasti")["store"]
    assert marasti["label"] == {"kind": "opened_recently", "date": "2026-03-16"}
    titan = get("/summary", months=18, store="titan")["store"]
    assert titan["label"]["kind"] == "open_since"
    assert 40 < titan["card_receipt_share_pct"] < 50


def test_invalid_parameters_are_rejected(client):
    assert client.get("/api/summary", params={"months": 12}).status_code == 422
    assert client.get("/api/summary", params={"county": "atlantida"}).status_code == 404
    assert client.get("/api/summary", params={"store": "deva", "county": "cluj"}).status_code == 404


def test_meta_describes_every_period(get):
    periods = {p["length"]: p for p in get("/meta")["periods"]}
    assert sorted(periods) == [3, 6, 18]
    assert periods[3]["months"] == ["2026-08", "2026-09", "2026-10"]
    assert periods[3]["comparison_months"] == ["2025-08", "2025-09", "2025-10"]
    assert periods[18]["comparison_months"] is None

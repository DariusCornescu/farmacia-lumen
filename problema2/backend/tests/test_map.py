"""Map endpoint: county values, color steps and store points."""

import pytest


def test_map_lists_the_16_counties_with_stores(get):
    body = get("/map", months=18, measure="revenue")
    assert len(body["counties"]) == 16
    assert sum(c["store_count"] for c in body["counties"]) == 21
    assert sum(c["value"] for c in body["counties"]) == pytest.approx(47_680_504.42, abs=0.05)


def test_revenue_uses_five_steps_ordered_by_value(get):
    body = get("/map", months=18, measure="revenue")
    assert {c["bucket"] for c in body["counties"]} == {1, 2, 3, 4, 5}
    by_value = sorted(body["counties"], key=lambda c: c["value"])
    assert [c["bucket"] for c in by_value] == sorted(c["bucket"] for c in by_value)
    assert [step["bucket"] for step in body["legend"]] == [1, 2, 3, 4, 5]
    assert all(step["min"] <= step["max"] for step in body["legend"])


def test_target_measure_uses_status_instead_of_steps(get):
    body = get("/map", months=18, measure="target")
    constanta = next(c for c in body["counties"] if c["slug"] == "constanta")
    assert constanta["bucket"] is None
    assert constanta["target_status"] == "below"
    assert body["legend"] == []
    assert {c["target_status"] for c in body["counties"]} <= {"met", "near", "below"}


def test_county_without_open_stores_has_no_value(get):
    body = get("/map", months=3, measure="revenue")
    hunedoara = next(c for c in body["counties"] if c["slug"] == "hunedoara")
    assert hunedoara["value"] is None
    assert hunedoara["bucket"] is None


def test_store_points_carry_status_and_sparkline(get):
    stores = {s["slug"]: s for s in get("/map", months=18)["stores"]}
    assert len(stores) == 21
    assert stores["deva"]["status"] == "closed"
    assert stores["deva"]["closed_on"] == "2026-06-30"
    assert stores["deva"]["sparkline"][-4:] == [None, None, None, None]
    assert stores["cluj-marasti"]["status"] == "new"
    assert stores["cluj-marasti"]["sparkline"][:10] == [None] * 10
    assert all(s["lat"] and s["lon"] for s in stores.values())


def test_profit_measure_sums_to_total_profit(get):
    body = get("/map", months=18, measure="profit")
    assert sum(c["value"] for c in body["counties"]) == pytest.approx(15_052_057.43, abs=0.05)

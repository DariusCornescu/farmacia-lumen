"""Customers endpoints."""

import pytest


def test_network_summary_matches_the_analysis(get):
    body = get("/customers/summary", months=18)
    assert body["members"] == 26_000
    assert body["never_bought"] == 1_491
    assert body["unknown_age"] == 1_151
    assert body["card_receipt_share_pct"] == 45.8


def test_member_counts_ignore_the_period(get):
    short, full = get("/customers/summary", months=3), get("/customers/summary", months=18)
    assert (short["members"], short["never_bought"], short["unknown_age"]) == (
        full["members"],
        full["never_bought"],
        full["unknown_age"],
    )


def test_county_summary_is_a_subset(get):
    cluj = get("/customers/summary", months=18, county="cluj")
    assert cluj["county"] == {"slug": "cluj", "name": "Cluj"}
    assert cluj["members"] == 2_807
    assert 0 < cluj["never_bought"] < cluj["members"]


def test_age_groups_exclude_placeholder_birth_years(get):
    body = get("/customers/age-groups")
    assert [g["label"] for g in body["groups"]] == ["18–24", "25–34", "35–44", "45–54", "55–64", "65+"]
    assert body["known"] == 26_000 - 1_151
    assert sum(g["members"] for g in body["groups"]) == body["known"]
    assert body["unknown"]["members"] == 1_151
    assert body["unknown"]["pct_of_all"] == 4.4
    assert body["groups"][0]["pct_of_known"] == 3.9
    assert sum(g["pct_of_known"] for g in body["groups"]) == pytest.approx(100, abs=0.3)


def test_age_category_mix_rows_sum_to_100(get):
    body = get("/customers/age-category-mix", months=18)
    assert len(body["categories"]) == 6
    assert len(body["rows"]) == 6
    for row in body["rows"]:
        assert sum(row["shares"]) == pytest.approx(100, abs=0.4)


def test_baby_products_divide_the_age_groups_most(get):
    insight = get("/customers/age-category-mix", months=18)["insight"]
    assert insight["category"]["slug"] == "mama-si-copil"
    assert insight["highest_group"] == "35–44"
    assert insight["lowest_group"] == "65+"
    assert insight["spread_pp"] == round(insight["highest_pct"] - insight["lowest_pct"], 1)


def test_age_by_county_covers_every_county(get):
    body = get("/customers/age-by-county")
    assert len(body["rows"]) == 16
    assert sum(row["members"] for row in body["rows"]) == 26_000
    assert sum(row["unknown"] for row in body["rows"]) == 1_151
    for row in body["rows"]:
        assert sum(row["shares"]) == pytest.approx(100, abs=0.4)


def test_unknown_county_is_rejected(client):
    assert client.get("/api/customers/summary", params={"county": "atlantida"}).status_code == 404


def test_age_by_county_compares_every_county_with_the_network(get):
    body = get("/customers/age-by-county")
    network = get("/customers/age-groups")
    assert body["network_shares"] == [group["pct_of_known"] for group in network["groups"]]
    for row in body["rows"]:
        assert len(row["diff_pp"]) == len(body["groups"])
        # The county shares are rounded, so the gap matches them to within rounding.
        for share, diff, reference in zip(row["shares"], row["diff_pp"], body["network_shares"], strict=True):
            assert diff == pytest.approx(share - reference, abs=0.11)
        # Shares above and below the network balance out across the age groups.
        assert sum(row["diff_pp"]) == pytest.approx(0, abs=0.4)

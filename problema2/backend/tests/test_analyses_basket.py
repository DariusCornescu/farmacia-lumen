"""Basket section. The figures match the basket analyses of the data exploration page."""

import pytest


def test_single_item_receipts_match_the_exploration(get):
    receipts = get("/analyses/basket", months=18)["receipts"]
    assert receipts["receipts"] == 457_950
    assert receipts["single"] == 310_694
    assert receipts["single_pct"] == 67.8
    assert (receipts["avg_value"], receipts["avg_single"], receipts["avg_multi"]) == (104.43, 71.3, 174.35)


def test_receipt_sizes_agree_with_the_raw_receipts(get, raw):
    body = get("/analyses/basket", months=3, store="titan")
    months = tuple(body["period"]["months"])
    month_list = ", ".join("?" * len(months))
    count = raw.execute(
        f"""SELECT COUNT(DISTINCT v.id_bon) FROM vanzari v JOIN bonuri b ON b.id = v.id_bon
            JOIN magazine m ON m.id = b.id_magazin
            WHERE v.cantitate > 0 AND m.nume LIKE '%Titan' AND substr(b.cand, 1, 7) IN ({month_list})""",
        months,
    ).fetchone()[0]
    assert body["receipts"]["receipts"] == count


def test_subcategories_bought_alone(get):
    rows = get("/analyses/basket", months=18)["subcategories"]
    assert len(rows) == 10
    face = rows[0]
    assert face["subcategory"] == "Îngrijire față"
    assert (face["single_receipts"], face["alone_pct"]) == (41_082, 49.4)
    singles = [row["single_receipts"] for row in rows]
    assert singles == sorted(singles, reverse=True)


def test_pairs_are_the_strongest_links_of_the_whole_network(get):
    body = get("/analyses/basket", months=18)
    assert body["pair_baskets"] == 147_256
    top = body["pairs"][0]
    assert (top["a"], top["b"]) == ("Spray SPF50 copii Solvera 150ml", "Lapte după plajă Sunmed 200ml")
    assert top["together"] == 35 and top["lift"] == pytest.approx(2.418)
    lifts = [pair["lift"] for pair in body["pairs"]]
    assert lifts == sorted(lifts, reverse=True) and all(lift > 1 for lift in lifts)
    assert all(pair["together"] >= body["pair_min_together"] for pair in body["pairs"])


def test_pairs_stay_network_wide_in_a_store(get):
    network = get("/analyses/basket", months=6)
    store = get("/analyses/basket", months=6, store="titan")
    assert store["pairs_scope"] == "country"
    assert store["pairs"] == network["pairs"]
    assert store["receipts"]["receipts"] < network["receipts"]["receipts"]

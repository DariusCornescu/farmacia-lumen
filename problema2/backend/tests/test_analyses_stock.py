"""Stock section. The statuses match the stock analysis of the data exploration page (3 safety days)."""


def test_network_status_counts_match_the_exploration(get):
    body = get("/analyses/stock/stores", months=18)
    assert body["total"]["counts"] == {"lipsa": 209, "putin": 72, "bine": 2718, "mult": 581}
    assert body["as_of"] == "2026-10-31"
    assert body["safety_days"] == 3


def test_store_rows_add_up_to_the_network(get):
    body = get("/analyses/stock/stores", months=6)
    open_rows = [row for row in body["rows"] if row["counts"] is not None]
    assert len(body["rows"]) == 21
    for status in ("lipsa", "putin", "bine", "mult"):
        assert sum(row["counts"][status] for row in open_rows) == body["total"]["counts"][status]
    assert sum(row["out_of_stock_days"] for row in body["rows"]) == body["total"]["out_of_stock_days"]
    # Most products missing first, the closed store last.
    missing = [row["counts"]["lipsa"] for row in open_rows]
    assert missing == sorted(missing, reverse=True)
    assert body["rows"][-1]["store"]["slug"] == "deva"


def test_a_closed_store_has_no_stock_but_keeps_its_days_out_of_stock(get):
    deva = get("/analyses/stock/stores", store="deva", months=6)["rows"][0]
    assert deva["counts"] is None and deva["median_cover_days"] is None
    # Deva closed on 30.06.2026: May and June are in the 6-month period, so it had open days.
    assert deva["out_of_stock_days"] > 0


def test_days_out_of_stock_follow_the_period(get):
    short = get("/analyses/stock/stores", months=3)["total"]
    long = get("/analyses/stock/stores", months=18)["total"]
    assert short["out_of_stock_days"] < long["out_of_stock_days"]
    # The stock itself is the state at the end of the data, whatever the period.
    assert short["counts"] == long["counts"]


def test_county_scope_keeps_its_stores_only(get):
    body = get("/analyses/stock/stores", county="cluj")
    assert {row["store"]["slug"] for row in body["rows"]} == {"cluj-centru", "cluj-marasti"}


def test_product_list_comes_in_pages_of_25_most_urgent_first(get):
    first = get("/analyses/stock/products", months=18)
    assert first["page_size"] == 25 and len(first["rows"]) == 25
    assert first["total_rows"] == 3580
    assert first["pages"] == 144
    assert {row["status"] for row in first["rows"]} == {"lipsa"}

    last = get("/analyses/stock/products", months=18, page=500)
    assert last["page"] == 144
    assert len(last["rows"]) == 3580 - 143 * 25


def test_product_list_filters_by_status_and_category(get):
    body = get("/analyses/stock/products", status="lipsa,putin", category="suplimente")
    assert body["statuses"] == ["lipsa", "putin"]
    assert body["category"]["slug"] == "suplimente"
    assert body["total_rows"] == body["counts"]["lipsa"] + body["counts"]["putin"]
    assert {row["status"] for row in body["rows"]} <= {"lipsa", "putin"}


def test_product_rows_explain_their_status(get):
    row = get("/analyses/stock/products", status="putin")["rows"][0]
    assert 0 < row["stock"] < row["demand_per_day"] * 3
    assert row["recommended"] >= row["stock"]


def test_unknown_status_is_rejected(client):
    assert client.get("/api/analyses/stock/products", params={"status": "nimic"}).status_code == 422


def test_missing_products_with_the_highest_demand_come_first(get):
    rows = get("/analyses/stock/products", status="lipsa")["rows"]
    demand = [row["demand_per_day"] for row in rows]
    assert demand == sorted(demand, reverse=True)


def test_overstock_puts_zero_demand_and_highest_cover_first(get):
    rows = get("/analyses/stock/products", status="mult")["rows"]
    covers = [row["cover_days"] for row in rows]
    non_null = [c for c in covers if c is not None]
    assert non_null == sorted(non_null, reverse=True)
    # Any zero-demand items (cover_days is None) precede finite cover rows.
    first_finite = next((i for i, c in enumerate(covers) if c is not None), len(covers))
    assert all(c is None for c in covers[:first_finite])


def test_cover_days_never_contradicts_putin_or_bine(get):
    putin = get("/analyses/stock/products", status="putin", months=18)["rows"]
    assert all(row["cover_days"] is not None and row["cover_days"] <= 3.0 for row in putin)
    bine = get("/analyses/stock/products", status="bine", months=18)["rows"]
    assert all(row["cover_days"] is not None and row["cover_days"] >= 3.0 for row in bine)


def test_closed_store_total_reflects_closed_status(get):
    body = get("/analyses/stock/stores", store="deva", months=6)
    assert body["total"]["store_status"] == "closed"

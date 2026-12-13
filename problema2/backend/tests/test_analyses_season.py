"""Season section. Event figures match the holidays analysis of the data exploration page."""


def test_all_events_of_the_data_at_18_months(get):
    body = get("/analyses/season", months=18)
    assert body["columns"][0] == "total" and len(body["columns"]) == 7
    assert len(body["events"]) == 9
    days = [event["date"] for event in body["events"]]
    assert days == sorted(days)


def test_christmas_and_new_year_match_the_exploration(get):
    events = {event["name"]: event for event in get("/analyses/season", months=18)["events"]}
    christmas = events["Crăciun 2025"]
    assert (christmas["before"][0], christmas["after"][0]) == (17.5, 5.3)
    assert christmas["baseline_days"] == 49
    assert christmas["offers"] == ["Crăciun: -20 lei la tensiometre"]
    assert events["Anul Nou 2026"]["before"][0] == 16.1


def test_only_events_inside_the_period(get):
    names = [event["name"] for event in get("/analyses/season", months=3)["events"]]
    assert names == ["Început an școlar 2026", "Început an universitar 2026"]


def test_test_offer_is_never_listed(get):
    for event in get("/analyses/season", months=18)["events"]:
        assert not any("TEST" in offer for offer in event["offers"])


def test_monthly_revenue_per_category_follows_scope_and_period(get, raw):
    body = get("/analyses/season", months=6, store="titan")
    assert len(body["months"]) == 6 and len(body["revenue"]) == 6
    titan_total = sum(value for series in body["revenue"] for value in series["values"] if value)
    months = tuple(body["months"])
    expected = raw.execute(
        f"""SELECT SUM(revenue) FROM agg_sales
            WHERE store_id = (SELECT id FROM magazine WHERE nume LIKE '%Titan')
              AND month IN ({", ".join("?" * len(months))})""",
        months,
    ).fetchone()[0]
    assert abs(titan_total - expected) < 1
    assert [marker["name"] for marker in body["markers"]] == [event["name"] for event in body["events"]]


def test_closed_and_unopened_store_days_are_excluded_from_event_baselines(get):
    # Deva closed on 2026-06-30, so post-closure days in July must not enter 1 Iunie 2026's baseline.
    deva_events = {e["name"]: e for e in get("/analyses/season", months=6, store="deva")["events"]}
    june_deva = deva_events["1 Iunie 2026"]
    assert june_deva["baseline_days"] < 45
    assert june_deva["before"][0] is not None and abs(june_deva["before"][0]) < 15

    # Cluj Mărăști opened on 2026-03-16, so pre-opening days in March must not enter Paște 2026's baseline.
    cm_events = {e["name"]: e for e in get("/analyses/season", months=18, store="cluj-marasti")["events"]}
    easter_cm = cm_events["Paște 2026"]
    assert easter_cm["baseline_days"] < 45

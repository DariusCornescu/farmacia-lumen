"""The answer guard: plain text within the length cap, and numbers checked against the figures."""

import json

from app.services.assistant.guard import MAX_ANSWER_CHARS, answer_numbers, check_answer, cut, plain_text

FIGURES = json.dumps(
    {
        "kpis": {"revenue": {"value": 16314755.18, "delta_pct": 5.5}, "receipts": {"value": 153191.0}},
        "counties": [
            {"name": "București", "value": 3345036.91},
            {"name": "Iași", "value": 1927300.67},
        ],
        "rows": [{"product": "Loțiune de corp Uremis 400ml", "stock": 0}],
    }
)


def test_markdown_becomes_plain_text():
    """Bold, headings, code marks and star bullets go; dash bullets stay."""
    answer = "## Răspuns\n**București** are `3.345.037 lei`.\n* Iași\n- Cluj"
    assert plain_text(answer) == "Răspuns\nBucurești are 3.345.037 lei.\n- Iași\n- Cluj"


def test_long_answer_is_cut_at_a_sentence():
    """Past the cap the answer ends at its last full sentence, marked as cut."""
    sentence = "Venitul a crescut în toate județele. "
    text, truncated = cut(sentence * 60)
    assert truncated
    assert len(text) <= MAX_ANSWER_CHARS + 2
    assert text.endswith(". …")


def test_short_answer_is_left_alone():
    assert cut("Scurt.") == ("Scurt.", False)


def test_numbers_are_read_the_romanian_way():
    """Thousands dots, decimal comma and 'milioane' are understood; small counts and years are skipped."""
    found = dict(
        answer_numbers("În 6 luni din 2026: 3.345.036 lei, 5,5%, 3,3 milioane lei și 153191 bonuri.")
    )
    assert found == {"3.345.036": 3345036.0, "5,5": 5.5, "3,3 milioane": 3_300_000.0, "153191": 153191.0}


def test_an_answer_from_the_figures_has_nothing_unmatched():
    """Rounded money, a percentage, a rounded total and a product's size all trace back to the figures."""
    answer = (
        "București are 3.345.037 lei (3.345.036 fără bani), Iași 1.927.301 lei, "
        "adică 3,3 milioane și 1,9 milioane. Venitul total este 16.314.755 lei, cu 5,5% mai mult. "
        "Uremis 400ml nu mai are stoc."
    )
    checked = check_answer(answer, FIGURES)
    assert checked.unmatched_numbers == ()
    assert not checked.truncated


def test_an_invented_number_is_reported():
    """A number the figures do not hold shows up as unmatched, as written in the answer."""
    checked = check_answer("Cluj are 2.500.000 lei.", FIGURES)
    assert checked.unmatched_numbers == ("2.500.000",)
    assert not checked.declares_calculation


def test_a_declared_calculation_is_flagged():
    """A share the model worked out is unmatched, but the answer says it is a calculation."""
    checked = check_answer("București are 20,5% din venit (calculat de mine).", FIGURES)
    assert checked.unmatched_numbers == ("20,5",)
    assert checked.declares_calculation


def test_negative_numbers_match_real_negatives_and_catch_sign_flips():
    figures = json.dumps({"delta_pct": -12.5, "positive_pct": 5.5, "loss": -2050.0})
    good = check_answer("Venitul a variat cu -12,5% și pierderea e -2.050 lei.", figures)
    assert good.unmatched_numbers == ()

    flipped = check_answer("Venitul a variat cu -5,5%.", figures)
    assert flipped.unmatched_numbers == ("-5,5",)


def test_thousands_separated_amounts_in_year_range_are_not_skipped():
    checked = check_answer("Campania a adus 2.050 lei în 2026.", FIGURES)
    assert checked.unmatched_numbers == ("2.050",)

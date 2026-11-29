"""Business rules of the dataset, kept in one place.

- Revenue, profit and units are net: returns are negative lines and reduce the totals.
- Birth years 1900 and 2008 are placeholders and mean "age unknown".
- The offer named "TEST - nu folosi" is excluded everywhere.
- Target attainment only counts store-months that have a target.
"""

import re
import unicodedata

UNKNOWN_BIRTH_YEARS = frozenset({1900, 2008})
TEST_OFFER_ID = 13

# Ages are computed for the last year in the data.
REFERENCE_YEAR = 2026
AGE_GROUPS: tuple[tuple[str, int, int], ...] = (
    ("18–24", 18, 24),
    ("25–34", 25, 34),
    ("35–44", 35, 44),
    ("45–54", 45, 54),
    ("55–64", 55, 64),
    ("65+", 65, 200),
)
AGE_GROUP_LABELS = tuple(label for label, _lo, _hi in AGE_GROUPS)

TARGET_MET_PCT = 100.0
TARGET_NEAR_PCT = 90.0


def age_group(birth_year: int | None) -> str | None:
    """Age group label, or None when the age is unknown."""
    if birth_year is None or birth_year in UNKNOWN_BIRTH_YEARS:
        return None
    age = REFERENCE_YEAR - birth_year
    for label, low, high in AGE_GROUPS:
        if low <= age <= high:
            return label
    return None


def target_status(attainment_pct: float | None) -> str:
    """'met' at 100% or more, 'near' from 90%, 'below' under 90%, 'no_data' without a target."""
    if attainment_pct is None:
        return "no_data"
    if attainment_pct >= TARGET_MET_PCT:
        return "met"
    if attainment_pct >= TARGET_NEAR_PCT:
        return "near"
    return "below"


def slugify(text: str) -> str:
    """'Cluj Mărăști' -> 'cluj-marasti'."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def pct(part: float, whole: float) -> float | None:
    """Percentage rounded to one decimal, or None when the whole is zero."""
    if not whole:
        return None
    return round(100 * part / whole, 1)


def growth_pct(current: float, previous: float) -> float | None:
    if not previous:
        return None
    return round(100 * (current / previous - 1), 1)

"""Checks on the model's answer before it reaches the person.

Two jobs:
- shape: the answer is plain text of bounded length, whatever the model wrote;
- grounding: every number in the answer is looked up in the figures the model was given.
  A number that is not there is either the model's own arithmetic (allowed when it says so)
  or invented. For now such numbers are only reported to the log, not blocked: the hostile
  question set (scripts/assistant_eval.py) measures how often they occur first.
"""

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass

MAX_ANSWER_CHARS = 1_200

# Romanian number format: -1.234.567 or 1234567, optionally with a decimal comma: -12,5.
ANSWER_NUMBER = re.compile(
    r"(?<![\w.,])([-−])?(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?(?![\w])(?:\s*(milioane|milion|mil\.?|mii)\b)?",
    re.IGNORECASE,
)
# Numbers inside the figures' own text, such as "400ml" in a product name.
TEXT_NUMBER = re.compile(r"-?\d+(?:[.,]\d+)?")
SCALES = {"milioane": 1e6, "milion": 1e6, "mil": 1e6, "mil.": 1e6, "mii": 1e3}
# Words the model is told to use when a number is its own calculation.
CALCULATION_WORDS = ("calculat", "calcul")
MARKDOWN_EMPHASIS = re.compile(r"(\*\*|__)(.+?)\1", re.DOTALL)
MARKDOWN_HEADING = re.compile(r"^\s{0,3}#{1,6}\s*", re.MULTILINE)
STAR_BULLET = re.compile(r"^(\s*)\*\s+", re.MULTILINE)


@dataclass(frozen=True)
class CheckedAnswer:
    text: str
    # Numbers in the answer that the figures do not contain, as written in the answer.
    unmatched_numbers: tuple[str, ...]
    # Whether the answer says some of its numbers are its own calculation.
    declares_calculation: bool
    truncated: bool


def plain_text(answer: str) -> str:
    """Strip the Markdown the instructions forbid: bold, headings, code marks, star bullets."""
    text = MARKDOWN_EMPHASIS.sub(r"\2", answer)
    text = MARKDOWN_HEADING.sub("", text)
    text = STAR_BULLET.sub(r"\1- ", text)
    text = text.replace("`", "")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def cut(text: str, limit: int = MAX_ANSWER_CHARS) -> tuple[str, bool]:
    """Keep the text within the limit, ending at a sentence when one ends late enough."""
    if len(text) <= limit:
        return text, False
    head = text[:limit]
    end = max(head.rfind(". "), head.rfind("! "), head.rfind("? "), head.rfind("\n"))
    if end >= limit * 0.6:
        return head[: end + 1].rstrip() + " …", True
    return head.rstrip() + "…", True


def answer_numbers(answer: str) -> Iterator[tuple[str, float]]:
    """Each number in the answer as written, with its value. Small unsigned integers (counts of
    months, days, list positions) and plain 4-digit years are skipped: they say nothing a lookup
    could check."""
    for match in ANSWER_NUMBER.finditer(answer):
        sign, whole, decimals, scale = match.groups()
        value = float(whole.replace(".", "") + (f".{decimals}" if decimals else ""))
        if scale:
            value *= SCALES[scale.lower()]
        elif sign is None and decimals is None:
            is_year = "." not in whole and 1900 <= value <= 2100
            if value <= 31 or is_year:
                continue
        if sign is not None:
            value = -value
        yield match.group(0).strip(), value


def figure_numbers(figures_json: str) -> list[float]:
    """Every number in the figures, including those written inside their text."""
    found: list[float] = []

    def walk(node: object) -> None:
        if isinstance(node, bool):
            return
        if isinstance(node, int | float):
            found.append(float(node))
        elif isinstance(node, str):
            found.extend(float(item.replace(",", ".")) for item in TEXT_NUMBER.findall(node))
        elif isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(json.loads(figures_json))
    return found


def matches(value: float, written: str, figures: list[float]) -> bool:
    """Whether a figure rounds to the number as the answer wrote it."""
    if any(word in written.lower() for word in ("mil", "mii")):
        tolerance = abs(value) * 0.05  # "3,3 milioane" stands for anything that rounds to it
    elif "," in written:
        tolerance = 0.051  # one decimal, as the instructions ask for percentages
    else:
        tolerance = 0.999  # whole lei, rounded or cut: 3.345.036,91 may be written 3.345.036 or 3.345.037
    return any(abs(figure - value) <= tolerance for figure in figures)


def check_answer(answer: str, figures_json: str) -> CheckedAnswer:
    """The answer as plain text within the length cap, and the numbers it could not ground."""
    text, truncated = cut(plain_text(answer))
    figures = figure_numbers(figures_json)
    unmatched = tuple(
        dict.fromkeys(
            written for written, value in answer_numbers(text) if not matches(value, written, figures)
        )
    )
    return CheckedAnswer(
        text=text,
        unmatched_numbers=unmatched,
        declares_calculation=any(word in text.lower() for word in CALCULATION_WORDS),
        truncated=truncated,
    )

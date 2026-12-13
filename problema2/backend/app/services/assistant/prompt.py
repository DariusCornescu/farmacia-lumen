from collections.abc import Sequence
from pathlib import Path

from app.schemas import AssistantTurn
from app.services.assistant.context import PageView

INSTRUCTIONS_PATH = Path(__file__).parent / "prompts" / "assistant.md"


MAX_QUESTION_CHARS = 500
# Earlier exchanges sent with a question: at most about 1 000 tokens.
MAX_HISTORY_CHARS = 3_000
PAGE_NAMES = {"harta": "Hartă", "grafice": "Grafice", "clienti": "Clienți", "analize": "Analize"}
SECTION_NAMES = {
    "stoc": "Stoc",
    "promotii": "Promoții",
    "sezon": "Sezon",
    "cos": "Coș",
    "produse": "Produse",
    "farmacii": "Farmacii",
}


MEASURE_NAMES = {"revenue": "venit", "profit": "profit", "target": "realizare target"}
STOCK_STATUS_NAMES = {"lipsa": "lipsă", "putin": "puțin", "bine": "bine", "mult": "prea mult"}


def describe_view(view: PageView) -> str:

    page = PAGE_NAMES[view.page]
    if view.section:
        page += f", secțiunea {SECTION_NAMES[view.section]}"

    scope = view.scope
    if scope.level == "store" and scope.store is not None:
        where = f"farmacia {scope.store.name} ({scope.store.city}, județul {scope.county})"
    elif scope.level == "county":
        where = f"județul {scope.county}"
    else:
        where = "toată rețeaua"
    if view.page == "clienti" and scope.level == "store":
        where += f"; pagina de clienți arată tot județul {scope.county}"

    months = view.period.months
    period = f"ultimele {view.period.length} luni ({months[0]} – {months[-1]})"
    if view.period.has_comparison:
        period += ", comparat cu aceleași luni de anul trecut"
    else:
        period += ", fără comparație cu anul anterior"

    lines = [f"Pagina: {page}", f"Nivel: {where}", f"Perioada: {period}"]
    if view.page == "harta":
        lines.append(f"Măsura pe hartă: {MEASURE_NAMES[view.measure]}")
    if view.category is not None:
        lines.append(f"Categorie filtrată: {view.category.name}")
    if view.page == "analize" and view.section == "stoc":
        labels = ", ".join(STOCK_STATUS_NAMES.get(s, s) for s in view.statuses)
        lines.append(f"Stări stoc afișate: {labels}")
    return "\n".join(lines)


def clean_question(question: str) -> str:

    without_tags = question.replace("<", " ").replace(">", " ")
    return " ".join(without_tags.split())


def page_label(page: str, section: str | None) -> str:
    """The page as a person reads it, e.g. Analize, secțiunea Produse."""
    label = PAGE_NAMES[page]
    return f"{label}, secțiunea {SECTION_NAMES[section]}" if section else label


def describe_history(history: Sequence[AssistantTurn]) -> str:
    """The earlier exchanges, oldest first, cleaned like the question.

    The browser sends them, so they are as untrusted as the question. When they are too long
    together the oldest go first: the latest exchange is the one a follow-up refers to.
    """
    turns = [
        f"Pagina: {page_label(turn.page, turn.section)}\n"
        f"Întrebare: {clean_question(turn.question)}\n"
        f"Răspuns: {clean_question(turn.answer)}"
        for turn in history
    ]
    while turns and sum(len(turn) for turn in turns) > MAX_HISTORY_CHARS:
        turns.pop(0)
    return "\n\n".join(turns)


def build_prompt(
    view: PageView, figures_json: str, question: str, history: Sequence[AssistantTurn] = ()
) -> str:
    """The blocks in a fixed order: where the person is, the figures, earlier exchanges, the question."""
    earlier = describe_history(history)
    return (
        f"<view>\n{describe_view(view)}\n</view>\n\n"
        f"<figures>\n{figures_json}\n</figures>\n\n"
        + (f"<history>\n{earlier}\n</history>\n\n" if earlier else "")
        + f"<question>\n{clean_question(question)}\n</question>"
    )

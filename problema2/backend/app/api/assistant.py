"""Assistant endpoint: one question about the page the person is looking at."""

import logging
import re
import secrets

from fastapi import APIRouter, HTTPException, Request, Response

from app.api.deps import Connection, StoresDep
from app.config import PERIOD_OPTIONS
from app.domain.periods import resolve_period
from app.domain.scope import Store, UnknownScopeError, resolve_scope
from app.schemas import AssistantAnswer, AssistantQuestion
from app.services.assistant import runner
from app.services.assistant.context import ContextTooLarge, PageView, build_context
from app.services.assistant.guard import check_answer
from app.services.assistant.limits import Refused, gate
from app.services.assistant.prompt import INSTRUCTIONS_PATH, build_prompt
from app.services.assistant.runner import AssistantError

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/assistant", tags=["assistant"])

# Quotas are kept per browser session, not per address: behind the dev proxy every visitor
# arrives from 127.0.0.1. The id is random and means nothing beyond "the same browser".
SESSION_COOKIE = "lumen_assistant"
SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{22}$")
SESSION_MAX_AGE = 30 * 24 * 60 * 60


def page_view(body: AssistantQuestion, stores: list[Store]) -> PageView:
    """Turn the request into the view it describes, refusing combinations no page has."""
    if (body.page == "analize") != (body.section is not None):
        raise HTTPException(status_code=422, detail="section goes with the 'analize' page and only with it")
    if body.months not in PERIOD_OPTIONS:
        raise HTTPException(status_code=422, detail=f"months must be one of {list(PERIOD_OPTIONS)}")
    try:
        scope = resolve_scope(stores, body.county, body.store)
    except UnknownScopeError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return PageView(body.page, body.section, scope, resolve_period(body.months))


def session_of(request: Request, response: Response) -> str:
    """The browser's session id from its cookie, or a new one sent back as a cookie."""
    current = request.cookies.get(SESSION_COOKIE, "")
    if SESSION_ID.match(current):
        return current
    session = secrets.token_urlsafe(16)
    response.set_cookie(
        SESSION_COOKIE,
        session,
        max_age=SESSION_MAX_AGE,
        path="/api/assistant",
        httponly=True,
        samesite="strict",
    )
    return session


# A plain `def`: the model call blocks for seconds, so FastAPI runs it on a worker thread.
@router.post("")
def ask(
    body: AssistantQuestion, request: Request, response: Response, conn: Connection, stores: StoresDep
) -> AssistantAnswer:
    view = page_view(body, stores)
    session = session_of(request, response)

    try:
        with gate.admit(session):
            figures = build_context(conn, view, stores)
            try:
                prompt = build_prompt(view, figures, body.question, body.history)
                reply = runner.run_model(prompt, INSTRUCTIONS_PATH)
            except AssistantError as error:
                spent = gate.spend.add(error.cost_usd)
                logger.warning(
                    "assistant call failed: %s (cost %.4f, today %.2f USD)", error, error.cost_usd, spent
                )
                raise HTTPException(
                    status_code=503, detail="the assistant is not available right now"
                ) from error
            spent = gate.spend.add(reply.cost_usd)
    except Refused as refusal:
        raise HTTPException(
            status_code=refusal.status,
            detail=refusal.detail,
            headers={"Retry-After": str(refusal.retry_after)},
        ) from refusal
    except ContextTooLarge as error:
        logger.error("assistant context over the cap: %s", error)
        raise HTTPException(status_code=503, detail="the assistant is not available right now") from error

    checked = check_answer(reply.text, figures)
    logger.info(
        "assistant page=%s section=%s in_tokens=%d out_tokens=%d cost=%.4f today=%.2f ms=%d "
        "unmatched=%s declared_calculation=%s truncated=%s",
        view.page,
        view.section,
        reply.input_tokens,
        reply.output_tokens,
        reply.cost_usd,
        spent,
        reply.duration_ms,
        list(checked.unmatched_numbers),
        checked.declares_calculation,
        checked.truncated,
    )
    if checked.unmatched_numbers and not checked.declares_calculation:
        logger.warning("assistant answer has numbers not in the figures: %s", list(checked.unmatched_numbers))
    return AssistantAnswer(answer=checked.text)

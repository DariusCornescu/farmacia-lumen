"""The assistant endpoint: what it sends to the model, and everything it refuses before the model runs."""

import pytest

from app.services.assistant import limits, runner
from app.services.assistant.runner import AssistantError, ModelReply

QUESTION = {"page": "harta", "months": 6, "question": "Care e venitul total?"}


@pytest.fixture(autouse=True)
def fresh_limits(client):
    """Each test starts with empty quotas, nothing spent and a new browser session."""
    limits.gate.reset()
    client.cookies.clear()
    yield
    limits.gate.reset()
    client.cookies.clear()


@pytest.fixture
def model(monkeypatch):
    """Replace the model call with a fake that records the prompts it was given."""
    prompts: list[str] = []

    def fake_run_model(prompt, instructions):
        prompts.append(prompt)
        return ModelReply(
            text="**Venitul** este 1.000 lei.",
            cost_usd=0.001,
            duration_ms=5,
            input_tokens=900,
            output_tokens=40,
        )

    monkeypatch.setattr(runner, "run_model", fake_run_model)
    return prompts


def test_answer_comes_back_and_the_prompt_carries_the_view(client, model):
    """A valid question reaches the model with the page's view, its figures and the question."""
    body = {"page": "analize", "section": "stoc", "county": "cluj", "months": 6, "question": "Ce lipsește?"}
    response = client.post("/api/assistant", json=body)
    assert response.status_code == 200
    # The guard strips the Markdown the instructions forbid.
    assert response.json() == {"answer": "Venitul este 1.000 lei."}
    (prompt,) = model
    assert "județul Cluj" in prompt
    assert '"stoc_pe_farmacii"' in prompt
    assert prompt.endswith("<question>\nCe lipsește?\n</question>")


def test_first_answer_starts_a_session(client, model):
    """The first answer sets an HttpOnly session cookie scoped to the assistant."""
    response = client.post("/api/assistant", json=QUESTION)
    cookie = response.headers["set-cookie"]
    assert cookie.startswith("lumen_assistant=")
    assert "HttpOnly" in cookie
    assert "Path=/api/assistant" in cookie
    assert "samesite=strict" in cookie.lower()
    # The same browser keeps its session: no new cookie on the next answer.
    assert "set-cookie" not in client.post("/api/assistant", json=QUESTION).headers


@pytest.mark.parametrize(
    "change",
    [
        {"page": "admin"},
        {"months": 12},
        {"question": "a"},
        {"question": "   "},
        {"question": "<<<"},
        {"question": "x" * 501},
        {"page": "analize"},
        {"section": "stoc"},
        {"page": "analize", "section": "salarii"},
    ],
)
def test_invalid_requests_never_reach_the_model(client, model, change):
    """Unknown pages, periods and sections, and questions too short or too long, get 422."""
    response = client.post("/api/assistant", json={**QUESTION, **change})
    assert response.status_code == 422
    assert model == []


EARLIER = {
    "page": "analize",
    "section": "produse",
    "question": "Ce produs are marja cea mai mare?",
    "answer": "Doar pe categorii.",
}


def test_history_reaches_the_model(client, model):
    """A follow-up carries the earlier exchange, so "try again" on another page can be understood."""
    body = {
        **QUESTION,
        "page": "grafice",
        "county": "bihor",
        "question": "mai încearcă",
        "history": [EARLIER],
    }
    assert client.post("/api/assistant", json=body).status_code == 200
    (prompt,) = model
    assert "<history>" in prompt
    assert "Ce produs are marja cea mai mare?" in prompt


@pytest.mark.parametrize(
    "history",
    [
        [EARLIER] * 4,
        [{**EARLIER, "answer": "x" * 1_300}],
        [{**EARLIER, "question": "x" * 501}],
        [{**EARLIER, "page": "admin"}],
        [{**EARLIER, "page": "harta", "section": "stoc"}],
        [{**EARLIER, "page": "analize", "section": None}],
        [{**EARLIER, "answer": ""}],
    ],
)
def test_invalid_history_never_reaches_the_model(client, model, history):
    """Too many turns, over-long or empty texts and unknown pages get 422."""
    response = client.post("/api/assistant", json={**QUESTION, "history": history})
    assert response.status_code == 422
    assert model == []


def test_unknown_store_is_not_found(client, model):
    """A store that does not exist gives 404, like on the other endpoints."""
    response = client.post("/api/assistant", json={**QUESTION, "store": "nu-exista"})
    assert response.status_code == 404
    assert model == []


def test_model_failure_becomes_a_clean_503_and_its_cost_counts(client, monkeypatch):
    """When the model call fails the client gets 503 without the reason, and the cost is still counted."""

    def failing_run_model(prompt, instructions):
        raise AssistantError("the model call exited with code 1", cost_usd=0.02)

    monkeypatch.setattr(runner, "run_model", failing_run_model)
    response = client.post("/api/assistant", json=QUESTION)
    assert response.status_code == 503
    assert "exited" not in response.text
    assert limits.gate.spend.spent_today() == pytest.approx(0.02)


def test_answers_add_to_the_days_spending(client, model):
    """Each answer's cost goes into the daily total."""
    client.post("/api/assistant", json=QUESTION)
    client.post("/api/assistant", json=QUESTION)
    assert limits.gate.spend.spent_today() == pytest.approx(0.002)


def test_session_quota_stops_one_browser_and_not_another(client, model):
    """Past its quota a session gets 429 with Retry-After; a new session can still ask."""
    for _ in range(limits.SESSION_QUESTIONS_PER_MINUTE):
        assert client.post("/api/assistant", json=QUESTION).status_code == 200
    refused = client.post("/api/assistant", json=QUESTION)
    assert refused.status_code == 429
    assert int(refused.headers["retry-after"]) >= 1
    assert len(model) == limits.SESSION_QUESTIONS_PER_MINUTE

    client.cookies.clear()
    assert client.post("/api/assistant", json=QUESTION).status_code == 200


def test_a_forged_session_id_gets_a_fresh_one(client, model):
    """Any cookie not signed by the server (even a well-formed 22-char id) is replaced."""
    for forged in ("../../etc", "a" * 22, f"{'a' * 22}.0000000000000000"):
        client.cookies.clear()
        client.cookies.set("lumen_assistant", forged, path="/api/assistant")
        response = client.post("/api/assistant", json=QUESTION)
        assert response.status_code == 200
        assert "lumen_assistant=" in response.headers["set-cookie"]


def test_context_too_large_does_not_charge_quota(client, model, monkeypatch):
    from app.services.assistant import context as context_mod

    monkeypatch.setattr(context_mod, "MAX_CONTEXT_CHARS", 10)
    response = client.post("/api/assistant", json=QUESTION)
    assert response.status_code == 503
    assert model == []
    assert limits.gate.server_minute.hits == {}


def test_spent_budget_turns_questions_away(client, model):
    """When the day's budget is spent the client gets 503, a retry time, and the model is not called."""
    limits.gate.spend.add(limits.gate.spend.budget_usd)
    response = client.post("/api/assistant", json=QUESTION)
    assert response.status_code == 503
    assert response.json()["detail"] == limits.BUDGET_SPENT
    assert int(response.headers["retry-after"]) >= 1
    assert model == []


def test_busy_assistant_asks_to_retry(client, model, monkeypatch):
    """When every call slot stays taken past the wait a new question gets 503 instead of hanging."""
    monkeypatch.setattr(limits.gate, "queue_wait_seconds", 0.05)
    held = [limits.gate.slots.acquire(blocking=False) for _ in range(limits.MAX_CONCURRENT_CALLS)]
    try:
        assert all(held)
        response = client.post("/api/assistant", json=QUESTION)
        assert response.status_code == 503
        assert response.json()["detail"] == limits.BUSY
        assert model == []
    finally:
        for _ in held:
            limits.gate.slots.release()

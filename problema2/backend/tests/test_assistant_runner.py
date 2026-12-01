"""The runner: the fixed command line, the reading of the CLI's JSON envelope, and the process handling.

No test here calls the real model. Where a process is needed, a short Python script stands in for the CLI.
"""

import json
import shutil
import sys
import time
from pathlib import Path

import pytest

from app.services.assistant import runner
from app.services.assistant.runner import AssistantError, build_command, build_env, parse_reply, run_model


def test_command_gives_the_model_no_tools_settings_or_session():
    """Every flag that shuts something off is there, with an empty value where it takes one."""
    command = build_command("cli", Path("instructions.md"))
    assert command[command.index("--tools") + 1] == ""
    assert command[command.index("--setting-sources") + 1] == ""
    assert "--strict-mcp-config" in command
    assert "--no-session-persistence" in command
    assert float(command[command.index("--max-budget-usd") + 1]) == runner.ASSISTANT_MAX_CALL_USD


def test_model_process_gets_only_the_variables_it_needs():
    """Server secrets stay out of the model's environment; the sign-in and the output cap go in."""
    env = build_env({"Path": "C:\\bin", "ANTHROPIC_API_KEY": "k", "LUMEN_DB": "x.db", "AWS_SECRET": "s"})
    assert env["Path"] == "C:\\bin"
    assert env["ANTHROPIC_API_KEY"] == "k"
    assert "LUMEN_DB" not in env and "AWS_SECRET" not in env
    assert env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] == str(runner.ASSISTANT_MAX_OUTPUT_TOKENS)


def test_reply_is_read_from_the_envelope():
    """The answer is trimmed, and cost, duration and token counts come along."""
    usage = {
        "input_tokens": 2,
        "cache_creation_input_tokens": 700,
        "cache_read_input_tokens": 2300,
        "output_tokens": 140,
    }
    envelope = {"result": " Salut. ", "total_cost_usd": 0.001, "duration_ms": 900, "usage": usage}
    reply = parse_reply(json.dumps(envelope))
    assert (reply.text, reply.cost_usd, reply.duration_ms) == ("Salut.", 0.001, 900)
    assert (reply.input_tokens, reply.output_tokens) == (3002, 140)


def test_an_answer_split_across_blocks_is_joined():
    """When the CLI continues an answer in a new request, every text block is kept, not just the last."""

    def assistant(*texts):
        content = [{"type": "thinking", "thinking": ""}] + [{"type": "text", "text": t} for t in texts]
        return json.dumps({"type": "assistant", "message": {"content": content}})

    stream = "\n".join(
        [
            json.dumps({"type": "system", "subtype": "init"}),
            assistant("Vara a adus cel mai mult, cu 10.604 lei peste "),
            assistant("așteptat."),
            json.dumps({"type": "result", "result": "așteptat.", "total_cost_usd": 0.01, "usage": {}}),
        ]
    )
    assert parse_reply(stream).text == "Vara a adus cel mai mult, cu 10.604 lei peste așteptat."


def test_an_error_envelope_keeps_its_cost():
    """A call stopped by a cap reports what it cost, so the daily budget can count it."""
    envelope = {"is_error": True, "subtype": "error_max_budget_usd", "total_cost_usd": 0.03}
    with pytest.raises(AssistantError, match="error_max_budget_usd") as raised:
        parse_reply(json.dumps(envelope))
    assert raised.value.cost_usd == 0.03


def test_odd_cost_and_duration_fall_back_to_zero():
    """A missing or non-numeric cost does not lose the answer."""
    reply = parse_reply(json.dumps({"result": "Salut.", "total_cost_usd": "n/a"}))
    assert (reply.cost_usd, reply.duration_ms) == (0.0, 0)


@pytest.mark.parametrize(
    "stdout",
    [
        "not json",
        json.dumps({"result": "x", "is_error": True}),
        json.dumps({"result": ""}),
        json.dumps({}),
        json.dumps(["a", "list"]),
        None,
    ],
)
def test_bad_output_raises(stdout):
    """Anything that is not an envelope with an answer becomes an AssistantError."""
    with pytest.raises(AssistantError):
        parse_reply(stdout)


@pytest.fixture
def fake_cli(monkeypatch):
    """Run a Python one-liner in place of the model CLI."""

    def use(code: str) -> None:
        monkeypatch.setattr(shutil, "which", lambda name: sys.executable)
        monkeypatch.setattr(
            runner, "build_command", lambda executable, instructions: [executable, "-c", code]
        )

    return use


def test_prompt_goes_in_on_stdin_and_the_answer_comes_back(fake_cli):
    """The stand-in reads the prompt from stdin and answers with its length."""
    fake_cli("import json, sys; print(json.dumps({'result': str(len(sys.stdin.read()))}))")
    assert run_model("12345", Path("instructions.md")).text == "5"


def test_missing_cli_is_reported(monkeypatch):
    """A machine without the CLI gives a clear error, not a crash."""
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(AssistantError, match="not installed"):
        run_model("x", Path("instructions.md"))


def test_failed_call_is_reported(fake_cli):
    """A CLI that exits with an error code gives an AssistantError."""
    fake_cli("import sys; sys.exit(3)")
    with pytest.raises(AssistantError, match="code 3"):
        run_model("x", Path("instructions.md"))


def test_failed_call_still_reports_its_cost(fake_cli):
    """When the CLI exits with an error but writes its envelope, the cost is kept."""
    fake_cli("import json, sys; print(json.dumps({'is_error': True, 'total_cost_usd': 0.014})); sys.exit(1)")
    with pytest.raises(AssistantError) as raised:
        run_model("x", Path("instructions.md"))
    assert raised.value.cost_usd == 0.014


def test_slow_call_is_stopped_at_the_timeout(fake_cli, monkeypatch):
    """A call that hangs is stopped, and the caller gets control back promptly."""
    fake_cli("import time; time.sleep(30)")
    monkeypatch.setattr(runner, "ASSISTANT_TIMEOUT_SECONDS", 0.5)
    started = time.monotonic()
    with pytest.raises(AssistantError, match="too long") as raised:
        run_model("x", Path("instructions.md"))
    assert time.monotonic() - started < 10
    # A stopped call reports no cost, so the per-call cap is counted against the budget.
    assert raised.value.cost_usd == runner.ASSISTANT_MAX_CALL_USD

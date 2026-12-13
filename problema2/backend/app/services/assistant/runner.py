"""Runs one headless model call and returns its answer.

The model gets no tools and no access to the database: everything it may use is in the
prompt this module is handed. That keeps the blast radius of a hostile question at zero.

Two caps come from the CLI itself. Both are backstops, not exact limits:
- `--max-budget-usd` is checked after each model turn, so a single-turn call can go past it;
- `CLAUDE_CODE_MAX_OUTPUT_TOKENS` caps each request. An answer that reaches it is continued in
  a new request, a few times, before the CLI gives up with an error.
Because of that continuation one answer can arrive as several text blocks, and the CLI's final
`result` field holds only the last one. The output is therefore read as a stream and every
text block is kept. The cost of a call that failed is still read from the CLI's final event,
so the daily budget counts it.
"""

import json
import logging
import os
import shutil
import signal
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from app.config import (
    ASSISTANT_CLI,
    ASSISTANT_MAX_CALL_USD,
    ASSISTANT_MAX_OUTPUT_TOKENS,
    ASSISTANT_MODEL,
    ASSISTANT_TIMEOUT_SECONDS,
)

logger = logging.getLogger(__name__)

# The only variables the model process inherits: what it needs to start, find its sign-in and
# reach the network. Anything else in the server's environment (database paths, other keys)
# stays out of it.
INHERITED_ENV = frozenset(
    {
        "PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "TEMP", "TMP",
        "HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA",
        "LANG", "LC_ALL", "XDG_CONFIG_HOME",
        "ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CONFIG_DIR",
        "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "NODE_EXTRA_CA_CERTS",
    }
)  # fmt: skip


class AssistantError(RuntimeError):
    """The model call failed, timed out or returned something unreadable."""

    def __init__(self, message: str, cost_usd: float = 0.0) -> None:
        super().__init__(message)
        # What the failed call still cost, when the CLI reported it.
        self.cost_usd = cost_usd


@dataclass(frozen=True)
class ModelReply:
    text: str
    cost_usd: float
    duration_ms: int
    input_tokens: int = 0
    output_tokens: int = 0


def build_command(executable: str, instructions: Path) -> list[str]:
    """The fixed command line. Nothing the user typed ever ends up in it."""
    # One flag and its value per line.
    # fmt: off
    return [
        executable,
        "--print",
        "--system-prompt-file", str(instructions),
        "--tools", "",  # no built-in tools: no files, no shell, no web
        "--strict-mcp-config",  # no tool servers from the machine's own settings
        "--setting-sources", "",  # no machine settings or instruction files
        "--no-session-persistence",  # every question starts from nothing
        "--output-format", "stream-json", "--verbose",  # every text block, not just the last
        "--model", ASSISTANT_MODEL,
        "--max-budget-usd", f"{ASSISTANT_MAX_CALL_USD:.2f}",
    ]
    # fmt: on


def build_env(source: dict[str, str] | None = None) -> dict[str, str]:
    """The model process's environment: the allowed variables, plus the output cap."""
    source = dict(os.environ) if source is None else source
    env = {name: value for name, value in source.items() if name.upper() in INHERITED_ENV}
    env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] = str(ASSISTANT_MAX_OUTPUT_TOKENS)
    return env


def as_number(value: object) -> float:
    """A number from the envelope, or zero when the field is missing or not a number."""
    return float(value) if isinstance(value, int | float) else 0.0


def read_events(stdout: str | None) -> list[dict]:
    """The JSON objects the CLI wrote, one per line; lines that are not one are skipped."""
    events = []
    for line in (stdout or "").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


def read_envelope(stdout: str | None) -> dict | None:
    """The CLI's final event (cost, usage, error flag), or None when there is none."""
    finals = [event for event in read_events(stdout) if event.get("type", "result") == "result"]
    return finals[-1] if finals else None


def answer_text(stdout: str | None, envelope: dict) -> object:
    """Every text block the model wrote, joined; the final event's `result` when the stream has none."""
    blocks = [
        block.get("text", "")
        for event in read_events(stdout)
        if event.get("type") == "assistant"
        for block in (event.get("message") or {}).get("content") or []
        if isinstance(block, dict) and block.get("type") == "text"
    ]
    return "".join(blocks) if blocks else envelope.get("result")


def token_counts(envelope: dict) -> tuple[int, int]:
    """Input tokens (fresh, cache writes and cache reads together) and output tokens."""
    usage = envelope.get("usage")
    if not isinstance(usage, dict):
        return 0, 0
    fields = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
    input_tokens = sum(int(as_number(usage.get(name))) for name in fields)
    return input_tokens, int(as_number(usage.get("output_tokens")))


def parse_reply(stdout: str | None) -> ModelReply:
    """Read the CLI's JSON envelope; raise when it reports an error or has no text."""
    envelope = read_envelope(stdout)
    if envelope is None:
        raise AssistantError("the model returned unreadable output")
    cost = as_number(envelope.get("total_cost_usd"))
    text = answer_text(stdout, envelope)
    if envelope.get("is_error") or not isinstance(text, str) or not text.strip():
        reason = envelope.get("subtype") or "no answer"
        raise AssistantError(f"the model did not return an answer ({reason})", cost_usd=cost)
    input_tokens, output_tokens = token_counts(envelope)
    return ModelReply(
        text=text.strip(),
        cost_usd=cost,
        duration_ms=int(as_number(envelope.get("duration_ms"))),
        input_tokens=input_tokens,
        output_tokens=output_tokens,
    )


def stop_process_tree(process: subprocess.Popen) -> None:
    """Stop the process and everything it started.

    On Windows the CLI is a .cmd shim, so the model runs in a grandchild. Killing only the
    shim leaves that grandchild running and holding the pipes, and the call would not return.
    On POSIX the child runs in its own session so we can signal its whole process group.
    """
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True, check=False)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except OSError:
            process.kill()


def run_model(prompt: str, instructions: Path) -> ModelReply:
    """Send the prompt on stdin and wait for the answer, up to the configured timeout."""
    executable = shutil.which(ASSISTANT_CLI)
    if executable is None:
        raise AssistantError(f"'{ASSISTANT_CLI}' is not installed on this machine")
    # An empty working directory, so no project instructions or files are picked up.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as empty_dir:
        process = subprocess.Popen(
            build_command(executable, instructions),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",  # a broken character becomes a replacement mark, never a crash
            cwd=empty_dir,
            env=build_env(),
            start_new_session=(os.name != "nt"),
        )
        try:
            stdout, stderr = process.communicate(prompt, timeout=ASSISTANT_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired as error:
            stop_process_tree(process)
            try:
                process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
            # A stopped call reports no cost. Count the per-call cap, the most it should have spent.
            raise AssistantError(
                "the model took too long to answer", cost_usd=ASSISTANT_MAX_CALL_USD
            ) from error
    if process.returncode != 0:
        # The CLI still writes its envelope when the model refused or hit a cap: keep the cost.
        envelope = read_envelope(stdout) or {}
        logger.warning("model call failed: %s", (stderr or "").strip()[:500] or envelope.get("subtype"))
        raise AssistantError(
            f"the model call exited with code {process.returncode}",
            cost_usd=as_number(envelope.get("total_cost_usd")),
        )
    return parse_reply(stdout)

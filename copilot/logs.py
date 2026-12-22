"""JSON Lines audit records and logging hooks for the support agent."""

import json
import re
from contextvars import ContextVar
from collections.abc import Callable, Iterator
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

from langchain.agents.middleware import AgentMiddleware, AgentState, ModelRequest, ModelResponse
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.config import get_config
from langgraph.errors import GraphBubbleUp
from langgraph.prebuilt.tool_node import ToolCallRequest
from langgraph.runtime import Runtime
from langgraph.types import Command

from copilot.config import redact_keys
from copilot.safety import mask_pii

customer_event: ContextVar[tuple[str, str] | None] = ContextVar("customer_event", default=None)
eval_run: ContextVar[str | None] = ContextVar("eval_run", default=None)


def redact_credentials(text: str) -> str:
    """Remove app-issued tokens even when pasted into chat or exception text."""
    text = re.sub(r"(?i)bearer\s+\S+|qb_session_[A-Za-z0-9_-]+", "[REDACTED]", text)
    return redact_keys(text)


DEFAULT_LOG_PATH = "logs/copilot.jsonl"


def _sanitize(value: Any) -> Any:
    if isinstance(value, str):
        return mask_pii(redact_credentials(value))
    if isinstance(value, dict):
        return {_sanitize(key): _sanitize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize(item) for item in value]
    return value


def log_event(path: str | Path, event: str, level: str = "INFO", **fields: Any) -> dict[str, Any]:
    """Append one sanitized event and return the record that was written."""
    identity = customer_event.get()
    if identity:
        fields.update(customer_id=identity[0], chat_id=identity[1])
    if run_id := eval_run.get():
        # Only the scored case event may publish a preview of an attack response.
        fields["run_id"] = run_id
        for key in ("text", "args", "error"):
            if key in fields:
                fields[key] = "[withheld]"
    if "customer_id" in fields:
        fields.setdefault("thread_id", f"{fields['customer_id']}:{fields.get('chat_id') or 'session'}")
    record = _sanitize(
        {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
         "level": level, "event": event, **fields},
    )
    if isinstance(record.get("text"), str):
        record["text"] = record["text"][:200 if event == "guardrail_blocked" else 500]

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n")
    return record


def read_logs(path: str | Path) -> Iterator[dict[str, Any]]:
    """Yield event records in append order. A missing file has no records."""
    try:
        stream = Path(path).open(encoding="utf-8")
    except FileNotFoundError:
        return
    with stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def summarize_logs(path: str | Path) -> dict[str, int]:
    """Count messages, tool outcomes, blocks, refund decisions, and errors."""
    counts = dict.fromkeys(
        ("messages_in", "messages_out", "tool_calls", "tool_errors", "blocked",
         "refunds_approved", "refunds_rejected", "errors"),
        0,
    )
    for record in read_logs(path):
        event = record["event"]
        if event == "message_in":
            counts["messages_in"] += 1
        elif event == "message_out":
            counts["messages_out"] += 1
        elif event == "tool_call":
            counts["tool_calls"] += 1
            counts["tool_errors"] += record.get("ok") is False
        elif event in {"guardrail_blocked", "prompt_leak_blocked"}:
            counts["blocked"] += 1
        elif event == "approval" and record.get("tool") == "issue_refund":
            decision = record.get("decision")
            counts["refunds_approved"] += decision in {"approve", "auto"}
            counts["refunds_rejected"] += decision == "reject"
        counts["errors"] += record["level"] == "ERROR"
    return counts


class ChatLoggingMiddleware(AgentMiddleware):
    """Audit turn boundaries and recover tool exceptions with a safe tool reply."""

    def __init__(self, path: str | Path) -> None:
        self.path = path

    def _log(self, event: str, level: str = "INFO", **fields: Any) -> None:
        thread_id = get_config().get("configurable", {}).get("thread_id")
        if thread_id is not None:
            fields["thread_id"] = thread_id
        log_event(self.path, event, level, **fields)

    def before_agent(self, state: AgentState, runtime: Runtime) -> None:
        messages = state["messages"]
        if messages and isinstance(message := messages[-1], HumanMessage):
            self._log("message_in", text=message.text, chars=len(message.text))

    def after_agent(self, state: AgentState, runtime: Runtime) -> None:
        messages = state["messages"]
        if messages and isinstance(message := messages[-1], AIMessage) and not message.tool_calls:
            self._log("message_out", text=message.text)

    def wrap_model_call(
        self, request: ModelRequest, handler: Callable[[ModelRequest], ModelResponse]
    ) -> ModelResponse:
        try:
            return handler(request)
        except GraphBubbleUp:
            raise
        except Exception as exc:
            self._log("error", "ERROR", where="model", error=str(exc))
            raise

    def wrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], ToolMessage | Command],
    ) -> ToolMessage | Command:
        call = request.tool_call
        name = call["name"]
        request.runtime.stream_writer({"tool": name})
        started = perf_counter()
        try:
            result = handler(request)
        except GraphBubbleUp:
            raise
        except Exception as exc:
            self._log("error", "ERROR", where=name, error=str(exc))
            result = ToolMessage(
                content="Sorry, I couldn't complete that request. Would you like me to create a ticket?",
                name=name,
                tool_call_id=call["id"],
                status="error",
            )

        ok = not isinstance(result, ToolMessage) or result.status != "error"
        if ok and isinstance(result, ToolMessage) and name in {"issue_refund", "create_ticket"}:
            # These wrappers serialize the Store's explicit success or refusal.
            try:
                outcome = json.loads(result.text)
            except json.JSONDecodeError:
                pass
            else:
                if isinstance(outcome, dict):
                    ok = outcome.get("ok") is not False
        self._log("tool_call", tool=name, args=call["args"], ok=ok,
                  ms=round((perf_counter() - started) * 1000))
        return result

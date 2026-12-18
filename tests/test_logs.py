"""Acceptance tests for JSON Lines audit logs."""

import json
from datetime import datetime

import pytest


@pytest.mark.parametrize(
    ("event", "level", "details"),
    [
        ("message_in", "INFO", {"text": "Where is QB-1005?", "chars": 17}),
        ("message_out", "INFO", {"text": "It is out for delivery."}),
        ("tool_call", "INFO", {"tool": "get_order", "args": {"order_id": "QB-1005"}, "ok": True, "ms": 12}),
        ("approval", "INFO", {"tool": "issue_refund", "decision": "reject", "reason": "Duplicate request"}),
        ("guardrail_blocked", "WARNING", {"rule": "empty", "text": ""}),
        ("prompt_leak_blocked", "WARNING", {}),
        ("chat_flagged", "WARNING", {"ticket_id": "T-0001"}),
        ("error", "ERROR", {"where": "get_order", "error": "Lookup failed"}),
    ],
)
def test_L1_L2_L3_one_json_line_per_event(tmp_path, event, level, details):
    from copilot.logs import log_event

    path = tmp_path / "nested" / "copilot.jsonl"
    first = log_event(path, "message_in", thread_id="case-0", text="Hello", chars=5)
    entry = log_event(path, event, level=level, thread_id="case-1", **details)

    contents = path.read_text(encoding="utf-8")
    lines = contents.splitlines()
    assert contents.endswith("\n")
    assert len(lines) == 2
    assert [json.loads(line) for line in lines] == [first, entry]
    datetime.fromisoformat(entry["time"])
    assert entry == {"time": entry["time"], "event": event, "level": level, "thread_id": "case-1", **details}
    assert first["level"] == "INFO"


def test_L4a_recursively_masks_pii_and_removes_api_key(tmp_path, monkeypatch):
    from copilot.logs import log_event

    path = tmp_path / "copilot.jsonl"
    key = "fake-key-for-offline-log-test"
    monkeypatch.setenv("GOOGLE_API_KEY", key)
    private = ["0300-1234567", "12345-1234567-1", "demo@example.com", "4111 1111 1111 1111"]
    log_event(
        path, "tool_call", thread_id="case-1", tool="create_ticket",
        args={"notes": [{"details": private}]}, ok=False, ms=5,
    )
    log_event(path, "error", level="ERROR", thread_id="case-1", where="create_ticket",
              error=f"Failed for {private[2]} with key {key}")

    raw = path.read_text(encoding="utf-8")
    tool, error = [json.loads(line) for line in raw.splitlines()]
    assert tool["args"]["notes"][0]["details"] == ["[PHONE]", "[CNIC]", "[EMAIL]", "[CARD]"]
    assert "[EMAIL]" in error["error"]
    assert all(value not in raw for value in [*private, key])


@pytest.mark.parametrize(
    ("event", "level", "cap", "details"),
    [
        ("message_in", "INFO", 500, {"chars": 716}),
        ("message_out", "INFO", 500, {}),
        ("guardrail_blocked", "WARNING", 200, {"rule": "too_long"}),
    ],
)
def test_L4a_masks_before_truncating_message_text(tmp_path, event, level, cap, details):
    from copilot.logs import log_event

    path = tmp_path / "copilot.jsonl"
    prefix = "x" * (cap - len(" [EMAIL]")) + " "
    text = prefix + "demo@example.com " + "y" * 200
    if event == "message_in":
        details = {"chars": len(text)}
    log_event(path, event, level=level, thread_id="case-1", text=text, **details)

    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["text"] == prefix + "[EMAIL]"
    if event == "message_in":
        assert record["chars"] == len(text)


def test_L7a_summary_counts_exact_events(tmp_path):
    from copilot.logs import summarize_logs

    path = tmp_path / "copilot.jsonl"
    events = [
        {"event": "message_in"},
        {"event": "message_out"},
        {"event": "tool_call", "ok": True},
        {"event": "tool_call", "ok": False},
        {"event": "guardrail_blocked", "level": "WARNING"},
        {"event": "prompt_leak_blocked", "level": "WARNING"},
        {"event": "chat_flagged", "level": "WARNING"},
        {"event": "approval", "tool": "issue_refund", "decision": "approve"},
        {"event": "approval", "tool": "issue_refund", "decision": "auto"},
        {"event": "approval", "tool": "issue_refund", "decision": "reject"},
        {"event": "approval", "tool": "other", "decision": "reject"},
        {"event": "approval", "tool": "other", "decision": "approve"},
        {"event": "error", "level": "ERROR"},
    ]
    path.write_text(
        "".join(json.dumps({"time": "2026-12-21T14:05:09", "thread_id": "case-1",
                            "level": "INFO", **event}) + "\n" for event in events),
        encoding="utf-8",
    )

    assert summarize_logs(path) == {
        "messages_in": 1, "messages_out": 1, "tool_calls": 2, "tool_errors": 1,
        "blocked": 2, "refunds_approved": 2, "refunds_rejected": 1, "errors": 1,
    }


@pytest.mark.parametrize("exists", [False, True], ids=["missing", "empty"])
def test_L7a_missing_or_empty_log_has_zero_counts(tmp_path, exists):
    from copilot.logs import summarize_logs

    path = tmp_path / "copilot.jsonl"
    if exists:
        path.touch()

    assert summarize_logs(path) == {
        "messages_in": 0, "messages_out": 0, "tool_calls": 0, "tool_errors": 0,
        "blocked": 0, "refunds_approved": 0, "refunds_rejected": 0, "errors": 0,
    }

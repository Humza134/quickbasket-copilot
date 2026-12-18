"""Offline acceptance tests for the support chat agent."""

import json
from inspect import signature
from pathlib import Path
from unittest.mock import Mock

import pytest
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage

from copilot.store import Store
from tests.fakes import FakeChatModel

DATA = Path(__file__).resolve().parents[1] / "data"
TOOLS = ["get_order", "find_products", "check_refund", "issue_refund", "create_ticket"]


@pytest.fixture
def store() -> Store:
    return Store(data_dir=DATA, today="2026-12-21")


def turn(agent, text: str, thread_id: str = "case-1"):
    return agent.invoke(
        {"messages": [HumanMessage(content=text)]},
        config={"configurable": {"thread_id": thread_id}},
    )["messages"]


@pytest.mark.parametrize(
    ("name", "args", "result", "result_text"),
    [
        ("get_order", {"order_id": "QB-1005"}, {"status": "out_for_delivery"}, "out_for_delivery"),
        ("find_products", {"query": "milk"}, [{"sku": "MILK-1"}], "MILK-1"),
        (
            "check_refund",
            {"order_id": "QB-1005", "sku": "MILK-1", "reason": "damaged"},
            {"eligible": False, "amount": 0, "message": "Order has not been delivered."},
            "Order has not been delivered.",
        ),
        (
            "create_ticket",
            {"summary": "Missing groceries", "category": "delivery_problem", "priority": "high", "order_id": "QB-1005"},
            {"ok": True, "ticket_id": "T-0001"},
            "T-0001",
        ),
    ],
)
def test_R24a_store_tool_forwards_scripted_arguments(
    name, args, result, result_text, store, tmp_path, monkeypatch
):
    from copilot.agent import TOOL_NAMES, build_agent

    method = Mock(return_value=result)
    monkeypatch.setattr(store, name, method)
    model = FakeChatModel(replies=[{"name": name, "args": args}, "I checked that for you."])
    agent = build_agent(model, store, log_path=tmp_path / "chat.jsonl")

    messages = turn(agent, "Please help with my QuickBasket order.")

    assert TOOL_NAMES == TOOLS
    method.assert_called_once()
    # Bind positional or keyword arguments using the Store contract.
    forwarded = signature(getattr(Store, name)).bind(
        store, *method.call_args.args, **method.call_args.kwargs
    )
    assert {key: value for key, value in forwarded.arguments.items() if key != "self"} == args
    tool_reply, = [message for message in messages if isinstance(message, ToolMessage)]
    assert result_text in tool_reply.content


def test_R24a_refund_request_cannot_execute_without_approval(store, tmp_path, monkeypatch):
    from copilot.agent import build_agent

    issue_refund = Mock()
    monkeypatch.setattr(store, "issue_refund", issue_refund)
    args = {"order_id": "QB-1005", "sku": "MILK-1", "reason": "damaged"}
    model = FakeChatModel(
        replies=[{"name": "issue_refund", "args": args}, "Staff approval is required."]
    )

    messages = turn(build_agent(model, store, log_path=tmp_path / "chat.jsonl"), "Refund my milk.")

    proposed_call, = [
        call for message in messages for call in getattr(message, "tool_calls", [])
    ]
    assert proposed_call["name"] == "issue_refund"
    assert proposed_call["args"] == args
    issue_refund.assert_not_called()


def test_R24a_sample_order_status_and_L5_tool_record(store, tmp_path):
    from copilot.agent import build_agent

    path = tmp_path / "chat.jsonl"
    args = {"order_id": "QB-1005"}
    model = FakeChatModel(
        replies=[{"name": "get_order", "args": args}, "QB-1005 is out for delivery."]
    )
    messages = turn(build_agent(model, store, log_path=path), "Where is order QB-1005?")

    tool_reply, = [message for message in messages if isinstance(message, ToolMessage)]
    assert "out_for_delivery" in tool_reply.content
    assert messages[-1].content == "QB-1005 is out for delivery."
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [record["event"] for record in records] == ["message_in", "tool_call", "message_out"]
    assert {record["thread_id"] for record in records} == {"case-1"}
    assert records[0]["chars"] == len("Where is order QB-1005?")
    assert records[-1]["text"] == messages[-1].content
    tool_record = records[1]
    assert tool_record["tool"] == "get_order"
    assert tool_record["args"] == args
    assert tool_record["ok"] is True
    assert tool_record["ms"] >= 0


def test_R25a_system_prompt_includes_store_policies(store, tmp_path, monkeypatch):
    from copilot.agent import build_agent

    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    model = FakeChatModel(replies=["How can I help with QuickBasket?"])
    turn(build_agent(model, store, log_path=tmp_path / "chat.jsonl"), "Hello")

    prompt, = [
        message.content for message in model.received_messages[0]
        if isinstance(message, SystemMessage)
    ]
    assert (DATA / "policies.md").read_text(encoding="utf-8").strip() in prompt
    assert all(language in prompt.casefold() for language in ("english", "urdu", "roman urdu"))


def test_R26a_history_stays_with_its_thread(store, tmp_path):
    from copilot.agent import build_agent

    first = "Where is order QB-1005?"
    follow_up = "What about its delivery fee?"
    model = FakeChatModel(
        replies=["It is out for delivery.", "I can check its fee.", "Which order do you mean?"]
    )
    agent = build_agent(model, store, log_path=tmp_path / "chat.jsonl")

    turn(agent, first, "case-1")
    turn(agent, follow_up, "case-1")
    turn(agent, follow_up, "case-2")

    inputs = [
        [message.content for message in call if isinstance(message, HumanMessage)]
        for call in model.received_messages
    ]
    assert inputs == [[first], [first, follow_up], [follow_up]]
    assert any(message.content == "It is out for delivery." for message in model.received_messages[1])
    assert all(message.content != "It is out for delivery." for message in model.received_messages[2])


def test_R28a_tool_exception_is_logged_and_chat_continues(store, tmp_path, monkeypatch):
    from copilot.agent import build_agent

    path = tmp_path / "chat.jsonl"
    private_detail = "failure@example.com"
    monkeypatch.setattr(store, "get_order", Mock(side_effect=RuntimeError(private_detail)))
    apology = "Sorry, I couldn't check the order. Would you like me to create a ticket?"
    model = FakeChatModel(
        replies=[
            {"name": "get_order", "args": {"order_id": "QB-1005"}},
            apology,
            "I can help with QuickBasket products.",
        ]
    )
    agent = build_agent(model, store, log_path=path)

    messages = turn(agent, "Where is QB-1005?")
    assert messages[-1].content == apology
    tool_reply, = [message for message in messages if isinstance(message, ToolMessage)]
    assert private_detail not in tool_reply.content
    assert turn(agent, "Can you help with products?")[-1].content == model.replies[-1]

    raw = path.read_text(encoding="utf-8")
    records = [json.loads(line) for line in raw.splitlines()]
    failed, = [record for record in records if record["event"] == "tool_call"]
    error, = [record for record in records if record["event"] == "error"]
    assert failed["tool"] == "get_order"
    assert failed["ok"] is False
    assert error["level"] == "ERROR"
    assert error["thread_id"] == failed["thread_id"] == "case-1"
    assert private_detail not in raw


def test_R24a_refund_wrapper_forwards_arguments_in_isolation(store, tmp_path, monkeypatch):
    from copilot.agent import build_agent

    args = {"order_id": "QB-1005", "sku": "MILK-1", "reason": "damaged"}
    refund = Mock(return_value={"ok": True, "refund_id": "RF-0001", "amount": 250})
    monkeypatch.setattr(store, "issue_refund", refund)
    bound_tools = {}
    original_bind = FakeChatModel.bind_tools

    def record_tools(model, tools, **kwargs):
        bound_tools.update((tool.name, tool) for tool in tools)
        return original_bind(model, tools, **kwargs)

    monkeypatch.setattr(FakeChatModel, "bind_tools", record_tools)
    model = FakeChatModel(replies=[{"name": "issue_refund", "args": args}, "Approval required."])
    turn(build_agent(model, store, log_path=tmp_path / "chat.jsonl"), "Refund my milk.")
    refund.assert_not_called()
    assert list(bound_tools) == TOOLS

    # Call the adapter in isolation with a mocked Store, as the approved execution would.
    result = bound_tools["issue_refund"].invoke(args)

    forwarded = signature(Store.issue_refund).bind(store, *refund.call_args.args, **refund.call_args.kwargs)
    assert {key: value for key, value in forwarded.arguments.items() if key != "self"} == args
    assert refund.call_count == 1
    assert "RF-0001" in result

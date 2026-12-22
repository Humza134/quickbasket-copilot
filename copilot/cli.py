"""Terminal commands for QuickBasket support chat and audit logs."""

import argparse
import json
from pathlib import Path
from typing import Any
from collections import deque
from uuid import uuid4

from langchain_core.messages import AIMessage
from langgraph.types import Command

from copilot import config
from copilot.agent import build_agent
from copilot.logs import DEFAULT_LOG_PATH, log_event, read_logs, summarize_logs
from copilot.safety import mask_pii
from copilot.store import Store
from copilot.tickets import TicketDesk, approve_refund_ticket, reject_refund_ticket


def refund_decisions(
    choices: list[tuple[str, str]], thread_id: str, log_path: str | Path
) -> Command:
    """Audit a batch of staff decisions and prepare the agent resume command."""
    decisions: list[dict[str, Any]] = []
    for decision, reason in choices:
        log_event(log_path, "approval", thread_id=thread_id, tool="issue_refund",
                  decision=decision, reason=reason)
        if decision == "approve":
            decisions.append({"type": "approve"})
        else:
            decisions.append({
                "type": "reject",
                "message": (
                    f"Staff rejected the refund: {mask_pii(reason)}. "
                    "Tell the customer politely that the refund was not issued."
                ),
            })
    return Command(resume={"decisions": decisions})


def _review_refund(args: dict[str, Any]) -> tuple[str, str]:
    details = ", ".join(f"{key}={mask_pii(str(value))}" for key, value in args.items())
    print(f"Refund request: {details}")
    while True:
        answer = input("Approve refund? [y/n]: ").strip().casefold()
        if answer in {"y", "yes", "approve", "n", "no", "reject"}:
            break
        print("Enter y to approve or n to reject.")
    decision = "approve" if answer in {"y", "yes", "approve"} else "reject"
    reason = input("Reason: ").strip()
    while not reason:
        reason = input("Enter a reason: ").strip()
    return decision, reason


def chat() -> None:
    """Run an interactive staff session with one thread per conversation."""
    agent = build_agent(config.get_model(), Store(), log_path=DEFAULT_LOG_PATH)
    thread_id = str(uuid4())
    while True:
        try:
            text = input("Customer> ")
            command = text.strip().lower()
            if command == "exit":
                return
            if command == "new":
                thread_id = str(uuid4())
                print("Started a new chat.")
                continue

            settings = {"configurable": {"thread_id": thread_id}}
            turn: dict[str, Any] | Command = {"messages": [{"role": "user", "content": text}]}
            while True:
                reply = None
                pending = ()
                for mode, data in agent.stream(turn, config=settings, stream_mode=["custom", "values"]):
                    if mode == "custom" and "tool" in data:
                        print(f"Using tool: {data['tool']}", flush=True)
                    elif mode == "values":
                        if data.get("messages"):
                            reply = data["messages"][-1]
                        if data.get("__interrupt__"):
                            pending = data["__interrupt__"]
                if not pending:
                    break
                choices = [
                    _review_refund(action["args"])
                    for interruption in pending
                    for action in interruption.value["action_requests"]
                ]
                turn = refund_decisions(choices, thread_id, DEFAULT_LOG_PATH)

            if isinstance(reply, AIMessage) and not reply.tool_calls:
                print(f"Copilot> {reply.text}")
        except (EOFError, KeyboardInterrupt):
            print()
            return


def show_logs(last: int | None) -> None:
    """Display counts or recent records from the default audit file."""
    if last is None:
        summary = summarize_logs(DEFAULT_LOG_PATH)
        print(f"{'Metric':<18} Count")
        for name, count in summary.items():
            print(f"{name:<18} {count:>5}")
        return

    records = deque(read_logs(DEFAULT_LOG_PATH), maxlen=last)
    for record in records:
        time = record.pop("time")
        level = record.pop("level")
        event = record.pop("event")
        thread_id = record.pop("thread_id", "-")
        details = " ".join(f"{key}={json.dumps(value, ensure_ascii=False)}" for key, value in record.items())
        print(f"{time} {level:<7} {event} [{thread_id}] {details}".rstrip())
    if not records:
        print("No log entries.")


def _staff(args: argparse.Namespace) -> None:
    path = config.backend_settings()["DB_PATH"]
    desk = TicketDesk(path)
    desk.log_path = DEFAULT_LOG_PATH
    action = args.action
    if action == "tickets":
        result = desk.open_tickets()
    elif action == "ticket":
        result = desk.get(args.ticket_id) or {"ok": False, "error": "Ticket not found."}
    elif action == "reply":
        result = desk.reply(args.ticket_id, args.text)
    elif action == "status":
        result = desk.set_status(args.ticket_id, args.status)
    elif action == "approve":
        result = approve_refund_ticket(desk, Store(db_path=path), args.ticket_id)
    else:
        result = reject_refund_ticket(desk, args.ticket_id, args.reason)
    if isinstance(result, dict) and result.get("ok") is False:
        print(result["error"])
        return
    if action in ("reply", "status", "reject"):
        result = desk.get(args.ticket_id)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> None:
    """Parse and run one CLI command."""
    parser = argparse.ArgumentParser(description="QuickBasket Support Copilot")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("chat", help="Start an interactive support chat")
    commands.add_parser("rebuild-index", help="Replace the help index from data/help")
    log_parser = commands.add_parser("logs", help="Review the audit log")
    log_parser.add_argument("--last", type=int, metavar="N", help="Show the N most recent entries")
    staff = commands.add_parser("staff", help="Manage support tickets")
    actions = staff.add_subparsers(dest="action", required=True)
    actions.add_parser("tickets")
    for name, extra in (("ticket", None), ("reply", "text"), ("status", "status"),
                        ("approve", None), ("reject", "reason")):
        command = actions.add_parser(name)
        command.add_argument("ticket_id")
        if extra:
            command.add_argument(extra)
    args = parser.parse_args(argv)
    if args.command == "staff":
        _staff(args)
        return
    if args.command == "chat":
        chat()
    elif args.command == "rebuild-index":
        from copilot.knowledge import build_index

        try:
            report = build_index(
                config.get_vector_client(), config.get_embeddings(),
                collection=config.help_index_name(),
            )
        except Exception:
            raise SystemExit("Help index rebuild failed. Check help pages and provider settings.") from None
        print(f"Pages: {report['pages']}, chunks: {report['chunks']}")
    else:
        if args.last is not None and args.last <= 0:
            log_parser.error("--last must be a positive integer")
        show_logs(args.last)


if __name__ == "__main__":
    main()

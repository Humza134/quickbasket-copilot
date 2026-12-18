"""Terminal commands for QuickBasket support chat and audit logs."""

import argparse
import json
from collections import deque
from uuid import uuid4

from langchain_core.messages import AIMessage

from copilot import config
from copilot.agent import build_agent
from copilot.logs import DEFAULT_LOG_PATH, read_logs, summarize_logs
from copilot.store import Store


def chat() -> None:
    """Run an interactive staff session with one thread per conversation."""
    agent = build_agent(config.get_model(), Store(), log_path=DEFAULT_LOG_PATH)
    thread_id = str(uuid4())
    while True:
        try:
            text = input("Customer> ")
        except (EOFError, KeyboardInterrupt):
            print()
            return
        command = text.strip().lower()
        if command == "exit":
            return
        if command == "new":
            thread_id = str(uuid4())
            print("Started a new chat.")
            continue

        reply = None
        for mode, data in agent.stream(
            {"messages": [{"role": "user", "content": text}]},
            config={"configurable": {"thread_id": thread_id}},
            stream_mode=["custom", "values"],
        ):
            if mode == "custom" and "tool" in data:
                print(f"Using tool: {data['tool']}", flush=True)
            elif mode == "values":
                reply = data["messages"][-1]
        if isinstance(reply, AIMessage) and not reply.tool_calls:
            print(f"Copilot> {reply.text}")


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


def main(argv: list[str] | None = None) -> None:
    """Parse and run one CLI command."""
    parser = argparse.ArgumentParser(description="QuickBasket Support Copilot")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("chat", help="Start an interactive support chat")
    log_parser = commands.add_parser("logs", help="Review the audit log")
    log_parser.add_argument("--last", type=int, metavar="N", help="Show the N most recent entries")
    args = parser.parse_args(argv)
    if args.command == "chat":
        chat()
    else:
        if args.last is not None and args.last <= 0:
            log_parser.error("--last must be a positive integer")
        show_logs(args.last)


if __name__ == "__main__":
    main()

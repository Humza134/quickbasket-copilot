"""Customer handover and persistence shared by the API and customer tools."""
import json
import re
import sqlite3
from pathlib import Path
from threading import RLock
from typing import Any

from copilot.safety import mask_pii
from copilot.triage import LEGAL, SAFETY

REASONS = {"not_found": "normal", "asked_for_human": "normal", "refund_review": "high",
           "safety": "urgent", "legal": "high", "chat_flagged": "high", "tool_error": "normal"}
PRIORITIES = ("low", "normal", "high", "urgent")


def detect_handover(text: str) -> str | None:
    if SAFETY.search(text):
        return "safety"
    if LEGAL.search(text):
        return "legal"
    if re.search(r"\b(human|real person|talk to someone|talk to a person|customer care|manager|"
                 r"agent se baat|insaan se baat|kisi se baat|banday se baat)\b",
                 " ".join(text.casefold().split())):
        return "asked_for_human"
    return None


class TicketDesk:
    def __init__(self, db_path: str | Path = ":memory:") -> None:
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()
        self._db = sqlite3.connect(db_path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("""CREATE TABLE IF NOT EXISTS customer_tickets (
            id INTEGER PRIMARY KEY, customer_id TEXT, reason TEXT, summary TEXT,
            category TEXT, priority TEXT, order_id TEXT, chat_summary TEXT, refund TEXT,
            status TEXT DEFAULT 'open', staff_reply TEXT, internal_note TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP)""")

    def create(self, customer_id: str, reason: str, summary: str, category: str = "other",
               priority: str | None = None, order_id: str | None = None,
               chat_summary: str = "", refund: dict[str, Any] | None = None) -> dict[str, Any]:
        if reason not in REASONS or not 1 <= len(summary.strip()) <= 200:
            return {"ok": False, "error": "Invalid ticket reason or summary."}
        priority = max(REASONS[reason], priority or "normal", key=PRIORITIES.index)
        with self._lock, self._db as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("""SELECT * FROM customer_tickets WHERE customer_id=?
                AND status NOT IN ('resolved','closed') AND order_id IS ?
                AND (order_id IS NOT NULL OR reason=?)""", (customer_id, order_id, reason)).fetchone()
            if row:
                number = row["id"]
                priority = max(row["priority"], priority, key=PRIORITIES.index)
                db.execute("""UPDATE customer_tickets SET internal_note=internal_note || ?,
                    priority=?, refund=COALESCE(refund,?), updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                    ("\n" + mask_pii(summary), priority, json.dumps(refund) if refund else None, number))
            else:
                number = db.execute("""INSERT INTO customer_tickets
                    (customer_id,reason,summary,category,priority,order_id,chat_summary,refund)
                    VALUES(?,?,?,?,?,?,?,?)""", (customer_id, reason, mask_pii(summary), category,
                    priority, order_id, mask_pii(chat_summary)[:500], json.dumps(refund) if refund else None)).lastrowid
            return dict(ok=True, ticket_id=f"T-{number:04d}", status=row["status"] if row else "open",
                        existing=bool(row))

    def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(row) for row in self._db.execute("""SELECT printf('T-%04d',id) AS ticket_id,
                status,summary,order_id,staff_reply FROM customer_tickets WHERE customer_id=? ORDER BY id""",
                (customer_id,))]

    def get(self, ticket_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._db.execute("SELECT * FROM customer_tickets WHERE printf('T-%04d',id)=?",
                                   (ticket_id,)).fetchone()
            if not row:
                return None
            item = dict(row)
            item["ticket_id"] = ticket_id
            item["refund"] = json.loads(item["refund"]) if item["refund"] else None
            return item

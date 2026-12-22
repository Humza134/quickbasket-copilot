"""Customer handover and persistence shared by the API and customer tools."""
import json
import re
import sqlite3
from contextlib import ExitStack
from pathlib import Path
from threading import RLock
from typing import Any

from copilot.logs import DEFAULT_LOG_PATH, log_event
from copilot.store import Store
from copilot.safety import mask_pii
from copilot.triage import LEGAL, SAFETY

REASONS = {"not_found": "normal", "asked_for_human": "normal", "refund_review": "high",
           "safety": "urgent", "legal": "high", "chat_flagged": "high", "tool_error": "normal"}
PRIORITIES = ("low", "normal", "high", "urgent")


MOVES = {
    "open": ("in_progress", "waiting_on_customer", "resolved"),
    "in_progress": ("waiting_on_customer", "resolved"),
    "waiting_on_customer": ("in_progress", "resolved"),
    "resolved": ("closed", "in_progress"),
    "closed": (),
}
STATUSES = tuple(MOVES)
CATEGORIES = ("order_status", "refund", "delivery_problem", "product_question", "complaint", "other")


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
        self.log_path: str | Path = DEFAULT_LOG_PATH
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
        if category not in CATEGORIES or (priority is not None and priority not in PRIORITIES):
            return {"ok": False, "error": "Invalid category or priority."}
        if refund is not None and (
            not order_id or not isinstance(refund, dict)
            or not all(isinstance(refund.get(k), str) and refund[k].strip() for k in ("sku", "refund_reason"))
            or not isinstance(refund.get("amount"), (int, float))
        ):
            return {"ok": False, "error": "Incomplete refund details."}
        priority = max(REASONS[reason], priority or "normal", key=PRIORITIES.index)
        with self._lock, self._db as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("""SELECT * FROM customer_tickets WHERE customer_id=?
                AND status NOT IN ('resolved','closed') AND order_id IS ?
                AND (order_id IS NOT NULL OR reason=?)""", (customer_id, order_id, reason)).fetchone()
            if row:
                number = row["id"]
                priority = max(row["priority"], priority, key=PRIORITIES.index)
                if refund and row["refund"] and json.loads(row["refund"])["sku"].upper() != refund["sku"].upper():
                    # Keep the first claim actionable and preserve the other details for staff.
                    summary += " | Additional refund request: " + json.dumps(refund)
                db.execute("""UPDATE customer_tickets SET internal_note=internal_note || ?,
                    priority=?, refund=COALESCE(refund,?), updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                    ("\n" + mask_pii(summary), priority, json.dumps(refund) if refund else None, number))
            else:
                number = db.execute("""INSERT INTO customer_tickets
                    (customer_id,reason,summary,category,priority,order_id,chat_summary,refund)
                    VALUES(?,?,?,?,?,?,?,?)""", (customer_id, reason, mask_pii(summary), category,
                    priority, order_id, mask_pii(chat_summary)[:500], json.dumps(refund) if refund else None)).lastrowid
        ticket_id = f"T-{number:04d}"
        status = row["status"] if row else "open"
        if row:
            self._updated(customer_id, ticket_id, status)
        else:
            log_event(self.log_path, "ticket_created", customer_id=customer_id, ticket_id=ticket_id,
                      reason=reason, priority=priority)
        return dict(ok=True, ticket_id=ticket_id, status=status, existing=bool(row))

    def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(row) for row in self._db.execute("""SELECT printf('T-%04d',id) AS ticket_id,
                status,summary,order_id,staff_reply FROM customer_tickets WHERE customer_id=? ORDER BY id""",
                (customer_id,))]

    def get(self, ticket_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._db.execute("SELECT * FROM customer_tickets WHERE printf('T-%04d',id)=?",
                                   (ticket_id,)).fetchone()
            return self._decode(row) if row else None

    @staticmethod
    def _decode(row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        item["ticket_id"] = f"T-{item.pop('id'):04d}"
        item["refund"] = json.loads(item["refund"]) if item["refund"] else None
        return item

    def open_tickets(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._db.execute("""SELECT * FROM customer_tickets
                WHERE status NOT IN ('resolved','closed')
                ORDER BY (priority='urgent') DESC, created_at, id""")
            return [self._decode(row) for row in rows]

    def _updated(self, owner: str, ticket_id: str, status: str) -> None:
        log_event(self.log_path, "ticket_updated", customer_id=owner,
                  ticket_id=ticket_id, status=status)

    def add_note(self, ticket_id: str, text: str) -> dict[str, Any]:
        with self._lock, self._db as db:
            db.execute("BEGIN IMMEDIATE")
            row = self.get(ticket_id)
            if not row:
                return {"ok": False, "error": "Ticket not found."}
            db.execute("""UPDATE customer_tickets SET internal_note=internal_note || ?,
                       updated_at=CURRENT_TIMESTAMP WHERE printf('T-%04d',id)=?""",
                       ("\n" + mask_pii(text), ticket_id))
        self._updated(row["customer_id"], ticket_id, row["status"])
        return {"ok": True}

    def set_status(self, ticket_id: str, status: str) -> dict[str, Any]:
        return self._change(ticket_id, status)

    def reply(self, ticket_id: str, text: str) -> dict[str, Any]:
        return self._change(ticket_id, "waiting_on_customer", reply=text)

    def _change(self, ticket_id: str, status: str, *, reply: str | None = None,
                review: bool = False, store: Store | None = None) -> dict[str, Any]:
        """Lock the review before checking it, and log only committed outcomes."""
        with self._lock, ExitStack() as stack:
            payment_db = stack.enter_context(store.transaction()) if store is not None else None
            db = self._db
            # Two independent :memory: databases have empty filenames.
            path = db.execute("PRAGMA database_list").fetchone()[2]
            if payment_db is not None and path and payment_db.execute(
                    "PRAGMA database_list").fetchone()[2] == path:
                db = payment_db
            else:
                stack.enter_context(db)
                db.execute("BEGIN IMMEDIATE")
            row = self.get(ticket_id)
            if not row:
                return {"ok": False, "error": "Ticket not found."}
            owner = row["customer_id"]
            if status not in MOVES[row["status"]]:
                return {"ok": False, "error": f"Invalid transition from {row['status']} to {status}."}
            if row["status"] == "resolved" and status == "in_progress":
                duplicate = db.execute("""SELECT 1 FROM customer_tickets WHERE customer_id=?
                    AND status NOT IN ('resolved','closed') AND order_id IS ?
                    AND (order_id IS NOT NULL OR reason=?)""",
                    (owner, row["order_id"], row["reason"])).fetchone()
                if duplicate:
                    return {"ok": False, "error": "Another ticket is already active."}
            claim = row["refund"]
            if review and not claim:
                return {"ok": False, "error": "No refund to review."}
            result: dict[str, Any] = {"ok": True}
            if store is not None:
                result = store.issue_refund(row["order_id"], claim["sku"], claim["refund_reason"])
                if not result["ok"]:
                    return result
            db.execute("""UPDATE customer_tickets SET status=?, staff_reply=COALESCE(?,staff_reply),
                       updated_at=CURRENT_TIMESTAMP WHERE printf('T-%04d',id)=?""",
                       (status, reply, ticket_id))
        if store is not None:
            log_event(self.log_path, "refund_paid", customer_id=owner,
                      refund_id=result["refund_id"], amount=result["amount"])
        self._updated(owner, ticket_id, status)
        return result


def approve_refund_ticket(desk: TicketDesk, store: Store, ticket_id: str) -> dict[str, Any]:
    return desk._change(ticket_id, "resolved", review=True, store=store)


def reject_refund_ticket(desk: TicketDesk, ticket_id: str, reason: str) -> dict[str, Any]:
    if not reason.strip():
        return {"ok": False, "error": "A rejection reason is required."}
    return desk._change(ticket_id, "resolved", review=True, reply=reason)

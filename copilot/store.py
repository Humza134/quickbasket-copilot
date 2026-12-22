"""QuickBasket orders, product search, simulated refunds, and tickets."""

import json
import re
import sqlite3
from contextlib import contextmanager
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from threading import RLock
from typing import Any, TypedDict

from copilot.config import store_today
from copilot.safety import mask_pii


_TICKET_CATEGORIES = frozenset(
    {"order_status", "refund", "delivery_problem", "product_question", "complaint", "other"}
)
_TICKET_PRIORITIES = frozenset({"low", "normal", "high", "urgent"})
_ALL_CATEGORY_REASONS = frozenset({"damaged", "wrong_item", "missing"})
_CATEGORY_REASONS = {
    "expired": frozenset({"fresh", "grocery"}),
    "not_working": frozenset({"electronics"}),
    "changed_mind": frozenset({"grocery", "household"}),
}


class RefundCheck(TypedDict):
    eligible: bool
    amount: int
    message: str


def normalize_order_id(text: str) -> str | None:
    """Convert a supported order ID to its canonical form."""
    match = re.fullmatch(r"#?QB[ -]?([0-9]{4})", text.strip(), re.IGNORECASE)
    return f"QB-{match[1]}" if match else None


def _normalize_reason(reason: str) -> str:
    return re.sub(r"[ -]+", "_", reason.strip().casefold())


def _refund_refusal(message: str) -> RefundCheck:
    return {"eligible": False, "amount": 0, "message": message}


class Store:
    """Read starter data and maintain independent in-memory support records."""

    def __init__(self, data_dir: str | Path = "data", today: str | None = None,
                 db_path: str | Path | None = None) -> None:
        directory = Path(data_dir)
        orders = json.loads((directory / "orders.json").read_text(encoding="utf-8"))
        products = json.loads((directory / "products.json").read_text(encoding="utf-8"))
        self._orders = {order["order_id"]: order for order in orders}
        self._products = {product["sku"].upper(): product for product in products}
        self._today = date.fromisoformat(store_today() if today is None else today)
        self._tickets: list[dict[str, Any]] = []
        self._refunds: list[dict[str, Any]] = []
        self._record_lock = RLock()
        self._db = None
        if db_path is not None:
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
            self._db = sqlite3.connect(db_path, check_same_thread=False)
            self._db.execute("""CREATE TABLE IF NOT EXISTS store_records (
                kind TEXT, number INTEGER, body TEXT, PRIMARY KEY(kind,number))""")
            self._refresh()

    def _refresh(self) -> None:
        if self._db is not None:
            for kind, items in (("refund", self._refunds), ("ticket", self._tickets)):
                items[:] = [json.loads(row[0]) for row in self._db.execute(
                    "SELECT body FROM store_records WHERE kind=? ORDER BY number", (kind,))]

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection | None]:
        """Allow review resolution and payment to share one SQLite commit."""
        with self._record_lock:
            if self._db is None or self._db.in_transaction:
                yield self._db
                return
            with self._db as db:
                db.execute("BEGIN IMMEDIATE")
                self._refresh()
                yield db

    @contextmanager
    def _record(self, kind: str, items: list[dict[str, Any]]) -> Iterator[None]:
        """Serialize the eligibility check and append across all store instances."""
        with self.transaction() as db:
            count = len(items)
            yield
            if db is not None and len(items) > count:
                db.execute("INSERT INTO store_records VALUES (?,?,?)",
                           (kind, len(items), json.dumps(items[-1])))

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        """Return order details with a masked phone and delivery note."""
        canonical_id = normalize_order_id(order_id)
        order = self._orders.get(canonical_id)
        if order is None:
            return None

        phone_digits = re.sub(r"[^0-9]", "", order["phone"])
        phone = "*****"
        if len(phone_digits) > 6:
            phone = f"{phone_digits[:4]}-*****{phone_digits[-2:]}"
        items = []
        for line in order["items"]:
            product = self._products[line["sku"].upper()]
            items.append(
                {
                    "sku": line["sku"],
                    "name": product["name"],
                    "category": product["category"],
                    "qty": line["qty"],
                    "price": line["price"],
                    "line_total": line["qty"] * line["price"],
                }
            )

        return {
            "order_id": order["order_id"],
            "customer_name": order["customer_name"],
            "phone": phone,
            "area": order["area"],
            "note": mask_pii(order["note"]),
            "status": order["status"],
            "placed_on": order["placed_on"],
            "delivered_on": order["delivered_on"],
            "items": items,
            "delivery_fee": order["delivery_fee"],
            "total": order["total"],
        }

    def find_products(self, query: str) -> list[dict[str, Any]]:
        """Find up to five catalog matches by name or SKU."""
        query = query.strip().casefold()
        if not query:
            return []

        matches = []
        for product in self._products.values():
            if query in product["name"].casefold() or query in product["sku"].casefold():
                matches.append(product.copy())
                if len(matches) == 5:
                    break
        return matches

    def check_refund(self, order_id: str, sku: str, reason: str) -> RefundCheck:
        """Check whether an order line is refundable and calculate its amount."""
        canonical_id = normalize_order_id(order_id)
        order = self._orders.get(canonical_id)
        if order is None:
            return _refund_refusal("Order not found.")
        if order["status"] != "delivered" or not order["delivered_on"]:
            return _refund_refusal("Only delivered orders are eligible for refunds.")

        sku = sku.upper()
        item = next((line for line in order["items"] if line["sku"].upper() == sku), None)
        if item is None:
            return _refund_refusal("The SKU is not on this order.")

        reason = _normalize_reason(reason)
        category = self._products[sku]["category"]
        if reason not in _ALL_CATEGORY_REASONS:
            categories = _CATEGORY_REASONS.get(reason)
            if categories is None:
                return _refund_refusal("The refund reason is not supported.")
            if category not in categories:
                return _refund_refusal("The refund reason does not apply to this category.")

        age = (self._today - date.fromisoformat(order["delivered_on"])).days
        if age < 0:
            return _refund_refusal("The delivery date is after the store date.")
        limit = 1 if category == "fresh" else 7
        if age > limit:
            return _refund_refusal("The refund window has closed.")

        with self._record_lock:
            if self._db is not None and not self._db.in_transaction:
                self._refresh()
            if any(refund["order_id"] == canonical_id and refund["sku"] == sku
                   for refund in self._refunds):
                return _refund_refusal("This item has already been refunded.")

        return {
            "eligible": True,
            "amount": item["qty"] * item["price"],
            "message": "The item is eligible for a refund.",
        }

    def issue_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Recheck eligibility and record one simulated refund on success."""
        with self._record("refund", self._refunds):
            check = self.check_refund(order_id, sku, reason)
            if not check["eligible"]:
                return {"ok": False, "error": check["message"]}

            refund_id = f"RF-{len(self._refunds) + 1:04d}"
            amount = check["amount"]
            self._refunds.append(
                {
                    "refund_id": refund_id,
                    "order_id": normalize_order_id(order_id),
                    "sku": sku.upper(),
                    "reason": _normalize_reason(reason),
                    "amount": amount,
                }
            )
        return {"ok": True, "refund_id": refund_id, "amount": amount}

    def create_ticket(
        self, summary: str, category: str, priority: str, order_id: str | None = None
    ) -> dict[str, Any]:
        """Record a valid support ticket with an optional order link."""
        if not 1 <= len(summary) <= 200:
            return {"ok": False, "error": "The summary must be 1 to 200 characters."}
        if category not in _TICKET_CATEGORIES:
            return {"ok": False, "error": "The ticket category is not supported."}
        if priority not in _TICKET_PRIORITIES:
            return {"ok": False, "error": "The ticket priority is not supported."}

        canonical_id = None
        if order_id is not None:
            canonical_id = normalize_order_id(order_id)
            if canonical_id not in self._orders:
                return {"ok": False, "error": "Order not found."}

        with self._record("ticket", self._tickets):
            ticket_id = f"T-{len(self._tickets) + 1:04d}"
            self._tickets.append(
                {
                    "ticket_id": ticket_id,
                    "summary": summary,
                    "category": category,
                    "priority": priority,
                    "order_id": canonical_id,
                }
            )
        return {"ok": True, "ticket_id": ticket_id}

    def list_tickets(self) -> list[dict[str, Any]]:
        """Return copies of this store's ticket records."""
        with self._record_lock:
            self._refresh()
            return [ticket.copy() for ticket in self._tickets]

    def list_refunds(self) -> list[dict[str, Any]]:
        """Return copies of this store's refund records."""
        with self._record_lock:
            self._refresh()
            return [refund.copy() for refund in self._refunds]

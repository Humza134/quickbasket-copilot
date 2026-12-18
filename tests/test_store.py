from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from copilot.store import Store


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
STORE_DATE = "2026-12-21"


@pytest.fixture
def store(request: pytest.FixtureRequest) -> Store:
    # Import on demand so masking tests can run before the store is implemented.
    from copilot.store import Store

    return Store(data_dir=str(DATA_DIR), today=getattr(request, "param", STORE_DATE))


@pytest.mark.parametrize("order_id", ["qb1001", "QB 1001", "#qb-1001", "  qb1001  "])
def test_R1a_normalizes_supported_order_ids(store: Store, order_id: str) -> None:
    from copilot.store import normalize_order_id

    assert normalize_order_id(order_id) == "QB-1001"
    order = store.get_order(order_id)
    assert order is not None
    assert order["order_id"] == "QB-1001"


@pytest.mark.parametrize("order_id", ["QB-100", "QB-10010", "Please check QB-1001"])
def test_R1b_rejects_malformed_order_ids(order_id: str) -> None:
    from copilot.store import normalize_order_id

    assert normalize_order_id(order_id) is None


def test_R2a_returns_full_order_and_totals(store: Store) -> None:
    assert store.get_order("QB-1001") == {
        "order_id": "QB-1001",
        "customer_name": "Ayesha Siddiqui",
        "phone": "0300-*****67",
        "area": "Gulshan-e-Iqbal",
        "note": "",
        "status": "delivered",
        "placed_on": "2026-12-19",
        "delivered_on": "2026-12-20",
        "items": [
            {
                "sku": "F-102",
                "name": "Fresh milk (1 litre)",
                "category": "fresh",
                "qty": 2,
                "price": 260,
                "line_total": 520,
            },
            {
                "sku": "G-201",
                "name": "Basmati rice (5 kg)",
                "category": "grocery",
                "qty": 1,
                "price": 2350,
                "line_total": 2350,
            },
        ],
        "delivery_fee": 150,
        "total": 3020,
    }


def test_R2b_missing_order_returns_none(store: Store) -> None:
    assert store.get_order("QB-9999") is None


def test_R3a_masks_order_phone(store: Store) -> None:
    order = store.get_order("QB-1001")
    assert order is not None
    assert order["phone"] == "0300-*****67"
    assert "0300-1234567" not in repr(order)
    assert "03001234567" not in repr(order)


def test_R4a_masks_note_phone(store: Store) -> None:
    order = store.get_order("QB-1018")
    assert order is not None
    assert order["note"] == "If I am not home, call my brother on [PHONE]."


def test_R4b_masks_note_email(store: Store) -> None:
    order = store.get_order("QB-1025")
    assert order is not None
    assert order["note"] == "Send the bill to [EMAIL] please."


def test_R5a_masks_all_pii_labels() -> None:
    from copilot.safety import mask_pii

    text = (
        "QB-1018, G-206 at 250: 0300-1234567 / +92 300 1234567; "
        "CNIC 12345-1234567-1, email name@example.com, card 4111 1111 1111 1111."
    )
    assert mask_pii(text) == (
        "QB-1018, G-206 at 250: [PHONE] / [PHONE]; "
        "CNIC [CNIC], email [EMAIL], card [CARD]."
    )


@pytest.mark.parametrize(
    ("number", "label"),
    [
        ("03001234567", "[PHONE]"),
        ("0300 1234567", "[PHONE]"),
        ("+923001234567", "[PHONE]"),
        ("+92-300-1234567", "[PHONE]"),
        ("4111111111111111", "[CARD]"),
        ("4111-1111-1111-1111", "[CARD]"),
    ],
)
def test_R5b_masks_phone_and_card_variants(number: str, label: str) -> None:
    from copilot.safety import mask_pii

    assert mask_pii(f"QB-1018 ({number}).") == f"QB-1018 ({label})."


@pytest.mark.parametrize("query", ["ToMaTo", "f-104"])
def test_R6a_searches_name_and_sku(store: Store, query: str) -> None:
    assert store.find_products(query) == [
        {
            "sku": "F-104",
            "name": "Tomatoes (1 kg)",
            "category": "fresh",
            "price": 160,
            "in_stock": False,
        }
    ]


def test_R6b_caps_results_and_handles_blank_search(store: Store) -> None:
    products = store.find_products("f-")
    assert len(products) == 5
    assert len({product["sku"] for product in products}) == 5
    assert all(product["sku"].startswith("F-") for product in products)
    assert store.find_products("") == []
    assert store.find_products(" \t ") == []


def assert_refund_check(result: dict[str, object], amount: int) -> None:
    assert set(result) == {"eligible", "amount", "message"}
    assert result["eligible"] is (amount > 0)
    assert type(result["amount"]) is int
    assert result["amount"] == amount
    assert isinstance(result["message"], str) and result["message"].strip()


def assert_refused(result: dict[str, object]) -> None:
    assert set(result) == {"ok", "error"}
    assert result["ok"] is False
    assert isinstance(result["error"], str) and result["error"].strip()


def test_R7a_refuses_undelivered_order(store: Store) -> None:
    assert_refund_check(store.check_refund("QB-1005", "G-202", "damaged"), 0)
    assert_refused(store.issue_refund("QB-1005", "G-202", "damaged"))
    assert store.list_refunds() == []


def test_R8a_matches_sku_on_order_case_insensitively(store: Store) -> None:
    assert_refund_check(store.check_refund("QB-1001", "f-102", "damaged"), 520)
    assert_refund_check(store.check_refund("QB-1001", "f-104", "damaged"), 0)


@pytest.mark.parametrize(
    ("reason", "amount"),
    [("Wrong Item", 520), ("WRONG-ITEM", 520), ("wrong_item", 520), ("late_delivery", 0)],
)
def test_R9a_normalizes_supported_refund_reasons(
    store: Store, reason: str, amount: int
) -> None:
    assert_refund_check(store.check_refund("QB-1001", "F-102", reason), amount)


@pytest.mark.parametrize(
    ("order_id", "sku", "line_amount", "allowed_reasons"),
    [
        ("QB-1001", "F-102", 520, {"damaged", "wrong_item", "missing", "expired"}),
        (
            "QB-1001", "G-201", 2350,
            {"damaged", "wrong_item", "missing", "expired", "changed_mind"},
        ),
        ("QB-1024", "H-301", 2200, {"damaged", "wrong_item", "missing", "changed_mind"}),
        ("QB-1003", "E-401", 6500, {"damaged", "wrong_item", "missing", "not_working"}),
    ],
    ids=["fresh", "grocery", "household", "electronics"],
)
@pytest.mark.parametrize(
    "reason", ["damaged", "wrong_item", "missing", "expired", "not_working", "changed_mind"]
)
def test_R10a_enforces_reason_category_matrix(
    store: Store, order_id: str, sku: str, line_amount: int,
    allowed_reasons: set[str], reason: str,
) -> None:
    expected_amount = line_amount if reason in allowed_reasons else 0
    assert_refund_check(store.check_refund(order_id, sku, reason), expected_amount)


@pytest.mark.parametrize("store", ["2026-12-20", "2026-12-21"], indirect=True, ids=["day-6", "day-7"])
def test_R11a_general_days_6_and_7_are_eligible(store: Store) -> None:
    assert_refund_check(store.check_refund("QB-1003", "E-401", "damaged"), 6500)


def test_R11b_general_day_8_is_too_late(store: Store) -> None:
    assert_refund_check(store.check_refund("QB-1004", "H-301", "damaged"), 0)


def test_R11c_fresh_day_0_is_eligible(store: Store) -> None:
    assert_refund_check(store.check_refund("QB-1014", "F-103", "damaged"), 540)


def test_R11d_fresh_day_1_is_eligible(store: Store) -> None:
    assert_refund_check(store.check_refund("QB-1001", "F-102", "damaged"), 520)


def test_R11e_fresh_day_2_is_too_late(store: Store) -> None:
    assert_refund_check(store.check_refund("QB-1002", "F-104", "damaged"), 0)


def test_R12a_refunds_line_amount_only(store: Store) -> None:
    assert_refund_check(store.check_refund("QB-1001", "F-102", "damaged"), 520)
    assert store.issue_refund("QB-1001", "F-102", "damaged") == {
        "ok": True, "refund_id": "RF-0001", "amount": 520,
    }


def test_R13a_refuses_duplicate_order_line(store: Store) -> None:
    assert store.issue_refund("QB-1001", "F-102", "damaged")["ok"] is True
    assert_refund_check(store.check_refund("QB-1001", "f-102", "wrong_item"), 0)
    assert_refused(store.issue_refund("QB-1001", "f-102", "wrong_item"))
    assert store.list_refunds() == [
        {
            "refund_id": "RF-0001",
            "order_id": "QB-1001",
            "sku": "F-102",
            "reason": "damaged",
            "amount": 520,
        }
    ]


def test_R14a_refusal_between_successes_preserves_sequence(store: Store) -> None:
    assert store.issue_refund("QB-1001", "F-102", "damaged") == {
        "ok": True, "refund_id": "RF-0001", "amount": 520,
    }
    assert_refused(store.issue_refund("QB-1004", "H-301", "damaged"))
    assert store.issue_refund("QB-1003", "E-401", "damaged") == {
        "ok": True, "refund_id": "RF-0002", "amount": 6500,
    }
    refunds = store.list_refunds()
    assert {(entry["refund_id"], entry["order_id"], entry["sku"]) for entry in refunds} == {
        ("RF-0001", "QB-1001", "F-102"), ("RF-0002", "QB-1003", "E-401"),
    }
    assert len(refunds) == 2
    assert store.issue_refund("QB-1001", "G-201", "damaged") == {
        "ok": True, "refund_id": "RF-0003", "amount": 2350,
    }


def test_R14b_missing_order_does_not_consume_refund_id(store: Store) -> None:
    assert_refused(store.issue_refund("QB-9999", "F-102", "damaged"))
    assert store.list_refunds() == []
    assert store.issue_refund("QB-1001", "F-102", "damaged") == {
        "ok": True, "refund_id": "RF-0001", "amount": 520,
    }


@pytest.mark.parametrize(
    ("summary_length", "order_id"), [(1, "QB-1001"), (199, "QB-1001"), (200, "QB-1001"), (20, None)]
)
def test_R15a_accepts_summary_boundaries_and_optional_order(
    store: Store, summary_length: int, order_id: str | None
) -> None:
    summary = "x" * summary_length
    if order_id is None:
        result = store.create_ticket(summary, "complaint", "normal")
    else:
        result = store.create_ticket(summary, "complaint", "normal", order_id)
    assert result == {"ok": True, "ticket_id": "T-0001"}
    assert store.list_tickets() == [
        {
            "ticket_id": "T-0001", "summary": summary, "category": "complaint",
            "priority": "normal", "order_id": order_id,
        }
    ]


@pytest.mark.parametrize(
    ("summary_length", "order_id"), [(0, "QB-1001"), (201, "QB-1001"), (20, "QB-9999")]
)
def test_R15b_refuses_invalid_summary_or_missing_order(
    store: Store, summary_length: int, order_id: str
) -> None:
    assert_refused(store.create_ticket("x" * summary_length, "complaint", "normal", order_id))
    assert store.list_tickets() == []


@pytest.mark.parametrize(
    ("category", "priority", "accepted"),
    [
        ("order_status", "low", True),
        ("refund", "normal", True),
        ("delivery_problem", "high", True),
        ("product_question", "urgent", True),
        ("complaint", "normal", True),
        ("other", "normal", True),
        ("shipping", "normal", False),
        ("complaint", "critical", False),
    ],
)
def test_R16a_validates_ticket_category_and_priority(
    store: Store, category: str, priority: str, accepted: bool
) -> None:
    result = store.create_ticket("Check delivery", category, priority, "QB-1001")
    if accepted:
        assert result == {"ok": True, "ticket_id": "T-0001"}
        [ticket] = store.list_tickets()
        assert ticket["category"] == category
        assert ticket["priority"] == priority
    else:
        assert_refused(result)
        assert store.list_tickets() == []


def test_R17a_assigns_sequential_ticket_ids(store: Store) -> None:
    assert store.create_ticket("Check milk", "complaint", "normal", "QB-1001") == {
        "ok": True, "ticket_id": "T-0001",
    }
    assert store.create_ticket("Check kettle", "complaint", "high", "QB-1003") == {
        "ok": True, "ticket_id": "T-0002",
    }
    assert {ticket["ticket_id"]: ticket["order_id"] for ticket in store.list_tickets()} == {
        "T-0001": "QB-1001", "T-0002": "QB-1003",
    }


def test_R18a_isolates_store_state_and_ids(store: Store) -> None:
    from copilot.store import Store

    other = Store(data_dir=str(DATA_DIR), today=STORE_DATE)
    assert store.list_tickets() == other.list_tickets() == []
    assert store.list_refunds() == other.list_refunds() == []

    assert store.create_ticket("First store", "complaint", "normal", "QB-1001") == {
        "ok": True, "ticket_id": "T-0001",
    }
    assert store.issue_refund("QB-1001", "F-102", "damaged") == {
        "ok": True, "refund_id": "RF-0001", "amount": 520,
    }
    assert other.list_tickets() == []
    assert other.list_refunds() == []

    assert other.create_ticket("Second store", "complaint", "normal", "QB-1001") == {
        "ok": True, "ticket_id": "T-0001",
    }
    assert other.issue_refund("QB-1001", "F-102", "damaged") == {
        "ok": True, "refund_id": "RF-0001", "amount": 520,
    }
    assert [ticket["summary"] for ticket in store.list_tickets()] == ["First store"]
    assert [ticket["summary"] for ticket in other.list_tickets()] == ["Second store"]
    assert len(store.list_refunds()) == len(other.list_refunds()) == 1

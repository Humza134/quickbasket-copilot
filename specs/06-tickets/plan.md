# Plan: Tickets, handover and staff desk

- Spec: specs/06-tickets/spec.md

## 1. Approach

Extend the existing Phase 2 desk and customer flow while retaining the Phase 1 store and staff chat.
Share the configured SQLite file between backend and terminal. Keep financial decisions in Store.
Run deterministic detection before the agent, triage each new case and append the T9 footer after the answer.
Write all offline tests first, then close verified gaps in small increments.

## 2. Files

| File | New or changed | What it does |
|---|---|---|
| copilot/tickets.py | Changed | Desk, detection, transitions and review decisions |
| copilot/store.py | Existing, change if needed | Persist refunds and Phase 1 tickets, revalidate payments |
| copilot/cli.py | Changed | Parse and dispatch staff commands |
| copilot/config.py | Reuse | Read DB_PATH via backend_settings and existing store date |
| copilot/customer_agent.py, copilot/api.py | Review and adjust | Session identity, tool results, handover and footer |
| copilot/triage.py, copilot/logs.py | Reuse | Structured triage and sanitized JSON Lines events |
| tests/test_tickets.py | New | All tests below, using tests/fakes.py |

## 3. Data

Use DB_PATH (default `db/quickbasket.db`) for both connections. Retain `customer_tickets` and separate Phase 1 `store_records`. Format the numeric ticket key as ticket_id on read. Example staff view before approval:

```json
{
  "ticket_id": "T-0001", "customer_id": "C-101", "order_id": "QB-1001",
  "category": "refund", "priority": "high", "status": "open",
  "reason": "refund_review", "summary": "Rice bag torn",
  "chat_summary": "Caller [REDACTED] reported damage",
  "created_at": "2026-12-21 10:00:00", "updated_at": "2026-12-21 10:00:00",
  "staff_reply": null, "internal_note": "",
  "refund": {"sku": "G-201", "amount": 2350, "refund_reason": "damaged"}
}
```

Store optional refund details as JSON. Validate summary length 1–200, mask chat context before limiting it to 500 and refresh updated_at on changes. Serialize lookup and insert/update in one SQLite write transaction. Match active records by owner plus order, or owner plus reason with no order. Append notes on reuse.

For payments, serialize the final eligibility check and durable write against current order and normalized SKU. Reload persisted history before assigning RF-0001 or its successor. Resolve only after confirmed payment. A failed connection must never report success.

## 4. Functions

`REASONS` maps not_found, asked_for_human and tool_error to normal, refund_review, legal and chat_flagged to high, and safety to urgent. Rank low < normal < high < urgent. Use the keys below for `STATUSES` and their destination sets for `MOVES`.

| Status | Destinations |
|---|---|
| open | in_progress, waiting_on_customer, resolved |
| in_progress | waiting_on_customer, resolved |
| waiting_on_customer | in_progress, resolved |
| resolved | closed, in_progress |
| closed | Empty set |

| Function | Input | Output | Rules |
|---|---|---|---|
| `detect_handover(text)` | Normalized message, R21/R22 and T5 phrases | First of `"safety"`, `"legal"`, `"asked_for_human"`, else `None` | T4–T5 |
| `TicketDesk(db_path=":memory:")` | SQLite path | Connected desk | T1 |
| `create(customer_id, reason, summary, category="other", priority=None, order_id=None, chat_summary="", refund=None)` | Validated fields above, higher of reason and supplied priority | Success with ok, ticket_id, status, existing or failure with ok false and error | T2, T4, T6, T7 |
| `get(ticket_id)` | Reference | Full dict or None | T2, T11 |
| `for_customer(customer_id)` | Session owner | List of dicts limited to ticket_id, status, summary, order_id, staff_reply | T10 |
| `open_tickets()` | No arguments | Active list excluding resolved and closed, urgent first then oldest within each group | T11 |
| `set_status(ticket_id, status)` | Requested move | ok true or ok false with error | T3 |
| `reply(ticket_id, text)` | Public text | Save reply and waiting_on_customer together under T3 | T11 |
| `add_note(ticket_id, text)` | Private text | Append without replacing prior notes | T7, T10 |
| `approve_refund_ticket(desk, store, ticket_id)` | Refund review | Call store.issue_refund with stored order, SKU and reason. Resolve and return ok, refund_id, amount or ok false with error and no payment | T8, T11 |
| `reject_refund_ticket(desk, ticket_id, reason)` | Required explanation | Save public reason and resolve without payment | T11 |
| `Store(data_dir="data", today=None, db_path=None)` | Optional file and date | Reload refunds and Phase 1 tickets when configured, retain original behavior otherwise | T1, X3 |

Use runtime identity only. Keep customer middleware order CustomerLoggingMiddleware → ToolCallLimitMiddleware → ModelCallLimitMiddleware → CustomerGuardrailMiddleware. Run triage_message for new tickets, recover verified order IDs and preserve defaults on failure. Restrict model-created reasons to not_found, asked_for_human, safety and legal. Route request_refund through Store checks (R7–R14), returning refused with message, paid with refund_id and amount through Rs 1,000, or ticket with ticket_id, status and amount above it. Keep staff mutations outside customer tools.

Use log_event at the customer and CLI boundaries after confirmed outcomes. Emit INFO ticket_created(ticket_id, reason, priority), ticket_updated(ticket_id, status), escalated(reason, ticket_id), refund_paid(refund_id, amount) and refund_ticket(ticket_id, amount). Log reuse as an update instead of a second creation. Preserve Phase 1 JSON Lines fields, add customer_id to customer lines, mask nested PII and errors and exclude keys and tokens.

## 5. Screens

Run `uv run python -m copilot.cli` or `python -m copilot.cli` in the active environment followed by one command. Dispatch via existing `main(argv)` without starting a model.

| Command | Terminal result |
|---|---|
| `staff tickets` | Active queue |
| `staff ticket <id>` | Full record or missing ticket message |
| `staff reply <id> "<text>"` | Saved response and waiting_on_customer |
| `staff status <id> <status>` | Updated status or transition error |
| `staff approve <id>` | Refund ID and amount or refusal reason |
| `staff reject <id> "<reason>"` | Resolved with public explanation |

Example chat ending for new or reused cases — “T-0001 (open). Our team replies within 24 hours.” Customer history uses only the five fields above.

## 6. Test plan

Use pytest offline with fake chat, embeddings and vector search, TestClient for authenticated routes, and memory SQLite by default. Use tmp_path for logs and isolated file databases for restart, shared connection and CLI tests. Capture CLI output and inspect saved state. Numbers identify rows for the task list.

| Test name | Checks criterion | Test file |
|---|---|---|
| 1. `test_t1_a_reconnect` | T1-a Reopen desk and Store on one file and recover reply and RF-0001. | tests/test_tickets.py |
| 2. `test_t2_a_details` | T2-a Check all example fields, masked context, defaults and unknown lookup. | tests/test_tickets.py |
| 3. `test_t2_b_limits` | T2-b Check 0/1/200/201 summary and 500/501 context lengths. | tests/test_tickets.py |
| 4. `test_t3_a_lifecycle` | T3-a Exercise every legal move and final closed state. | tests/test_tickets.py |
| 5. `test_t3_b_invalid` | T3-b Reject every other pair and unknown status without mutation. | tests/test_tickets.py |
| 6. `test_t4_a_precedence` | T4-a Smoke beats lawyer beats manager, unrelated text returns None. | tests/test_tickets.py |
| 7. `test_t4_b_triggers` | T4-b Help miss, third block and tool failure use reason defaults. | tests/test_tickets.py |
| 8. `test_t5_a_phrases` | T5-a Parameterize all ten phrases with mixed case and whitespace. | tests/test_tickets.py |
| 9. `test_t6_a_priority` | T6-a Check six triage outputs, QB-1001 recovery and both priority directions. | tests/test_tickets.py |
| 10. `test_t7_a_order` | T7-a Repeat across reasons and connections returns same ID and appends note. | tests/test_tickets.py |
| 11. `test_t7_b_reason` | T7-b Separate orderless reasons, owners and inactive cases. | tests/test_tickets.py |
| 12. `test_t8_a_threshold` | T8-a Rs 1,000 paid, Rs 1,001 high review unpaid. Verify tool JSON. | tests/test_tickets.py |
| 13. `test_t8_b_refusal` | T8-b Expired fresh line, invalid reasons and foreign orders leave no records. | tests/test_tickets.py |
| 14. `test_t9_a_footer` | T9-a New and reused references end with current status and exact promise. | tests/test_tickets.py |
| 15. `test_t10_a_privacy` | T10-a Verify middleware order. Spoofed identity cannot alter five-field owner projection. | tests/test_tickets.py |
| 16. `test_t11_a_queue` | T11-a Exclude inactive, urgent first then oldest. Check reply and note separation. | tests/test_tickets.py |
| 17. `test_t11_b_approve` | T11-b G-201 pays Rs 2,350 on day 7, fails on day 8 or repeat approval. | tests/test_tickets.py |
| 18. `test_t11_c_reject` | T11-c Require reason, publish it, resolve without payment. | tests/test_tickets.py |
| 19. `test_t12_a_events` | T12-a Verify five INFO payloads, masking, customer IDs and no false success. | tests/test_tickets.py |
| 20. `test_t13_a_authority` | T13-a Customer prompts and tool surface cannot decide reviews or change status. | tests/test_tickets.py |
| 21. `test_x2_a_automatic` | X2-a F-102 pays Rs 520 without fee or staff. Phase 1 still asks. | tests/test_tickets.py |
| 22. `test_x3_a_restart` | X3-a Repeated line refused after restart, number preserved, Phase 1 tickets restored. | tests/test_tickets.py |
| 23. `test_x4_a_fallback` | X4-a Force triage failure on review and retain reason defaults and order. | tests/test_tickets.py |
| 24. `test_t11_a_cli_reads` | T11-a Invoke staff tickets and staff ticket T-0001, compare queue and full details. | tests/test_tickets.py |
| 25. `test_t11_a_cli_updates` | T11-a Invoke staff reply and staff status, verify persisted text, state and illegal move error. | tests/test_tickets.py |
| 26. `test_t11_b_cli_approve` | T11-b Invoke staff approve, check payment output and expired review error. | tests/test_tickets.py |
| 27. `test_t11_c_cli_reject` | T11-c Invoke staff reject with quoted reason and verify public reply after reopen. | tests/test_tickets.py |
| 28. `test_t7_a_contention` | T7-a Two simultaneous handovers for one key leave one active ID. | tests/test_tickets.py |
| 29. `test_t8_a_contention` | T8-a Two stores attempting one line yield one payment. | tests/test_tickets.py |
| 30. `test_t1_a_unavailable` | T1-a Failed connection gives no payment confirmation. Reconnect and verify history. | tests/test_tickets.py |

## 7. Risks

- A crash between payment and resolution may leave a paid review active. Check durable history before retry and surface the mismatch to staff without a second payment.
- Multiple refund claims on one active ticket and reopening into an active duplicate remain open questions in spec §7. Preserve existing claims and flag conflicts for clarification before defining those flows.
- Shared connections can race. Exercise independent connections in rows 28–29 and verify durable counts, not just returned IDs.
- Customer data may leak via logs or projections. Inspect raw test logs and exact returned keys in rows 15 and 19.

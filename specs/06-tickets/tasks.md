# Tasks: Tickets, handover and staff desk

- Plan: specs/06-tickets/plan.md

Follow the numbered test rows in plan §6. Work in order and commit each completed task. Tick only after its check passes. Keep RED failures visible until GREEN. Use offline fixtures throughout.

## RED — write all tests before production changes

Run each group with `uv run pytest tests/test_tickets.py` and isolate failures by test name. Confirm the missing behavior causes each failure. Record already passing cases as regression coverage. Avoid module-level imports of missing helpers that would prevent collection of other tests.

- [x] 1 (T1,T2, 25 min): Round-trip fields and validate lengths and masking | Files: tests/test_tickets.py | Done when: rows 1–3 run and each expected failure or existing pass is verified.
- [x] 2 (T3, 25 min): Parameterize the full status matrix | Files: tests/test_tickets.py | Done when: rows 4–5 run and each expected failure or existing pass is verified.
- [x] 3 (T4,T5, 25 min): Exercise ordered detection, automatic triggers and phrases | Files: tests/test_tickets.py | Done when: rows 6–8 run and each expected failure or existing pass is verified.
- [x] 4 (T6,X4, 25 min): Stub successful and failed triage | Files: tests/test_tickets.py | Done when: rows 9,23 run and each expected failure or existing pass is verified.
- [x] 5 (T7, 25 min): Exercise repeat handovers and concurrent creation | Files: tests/test_tickets.py | Done when: rows 10–11,28 run and each expected failure or existing pass is verified.
- [x] 6 (T8,X2, 25 min): Check refusal, threshold and staff confirmation | Files: tests/test_tickets.py | Done when: rows 12–13,21 run and each expected failure or existing pass is verified.
- [x] 7 (T9,T10,T13, 25 min): Test authenticated replies, middleware order and access limits | Files: tests/test_tickets.py | Done when: rows 14–15,20 run and each expected failure or existing pass is verified.
- [x] 8 (T11, 25 min): Test queue, public replies and review decisions | Files: tests/test_tickets.py | Done when: rows 16–18 run and each expected failure or existing pass is verified.
- [x] 9 (T12, 25 min): Inspect captured JSON Lines for all outcomes and redaction | Files: tests/test_tickets.py | Done when: rows 19 run and each expected failure or existing pass is verified.
- [x] 10 (T1,X3,T8, 25 min): Test restart, competing payments and failed connection | Files: tests/test_tickets.py | Done when: rows 22,29–30 run and each expected failure or existing pass is verified.
- [x] 11 (T11,T3, 25 min): Capture CLI listing, detail, reply and status | Files: tests/test_tickets.py | Done when: rows 24–25 run and each expected failure or existing pass is verified.
- [x] 12 (T11,T8, 25 min): Capture CLI approval and rejection | Files: tests/test_tickets.py | Done when: rows 26–27 run and each expected failure or existing pass is verified.
- [x] 13 (T1–T13,X2–X4, 15 min): Review the complete RED baseline | Files: tests/test_tickets.py | Done when: all 30 named tests collect, all gaps have expected failures and no failure is due to fixture setup.

## GREEN — implement only verified gaps

Run the referenced tests after each task. Preserve passing paths and review any regression before advancing.

- [x] 14 (T1,X3, 25 min): Verify persistence and reload of both record kinds | Files: copilot/store.py | Done when: 1 and 22 recover history with Phase 1 defaults intact.
- [x] 15 (T8,X2,X3, 25 min): Serialize revalidation and payment under R7–R14 | Files: copilot/store.py | Done when: 29–30 prevent double payment and false success.
- [x] 16 (T2,T6, 25 min): Complete creation validation, decoding and projection | Files: copilot/tickets.py | Done when: 2–3 and 15 pass.
- [x] 17 (T3, 25 min): Define STATUSES and MOVES and enforce set_status | Files: copilot/tickets.py | Done when: 4–5 pass with unchanged records on rejection.
- [x] 18 (T4,T5, 25 min): Check REASONS and ordered handover matching | Files: copilot/tickets.py | Done when: 6 and 8 pass.
- [x] 19 (T7, 25 min): Implement add_note and protect duplicate lookup and update | Files: copilot/tickets.py | Done when: 10–11 and 28 pass.
- [x] 20 (T11,T3, 25 min): Add open_tickets and atomic reply handling | Files: copilot/tickets.py | Done when: 16 passes including queue order.
- [x] 21 (T8,T11, 25 min): Implement approval through Store and resolve on success | Files: copilot/tickets.py | Done when: 17 passes for day 7, day 8 and repeat attempts.
- [x] 22 (T11, 25 min): Implement rejection with required public reason | Files: copilot/tickets.py | Done when: 18 passes without payment.
- [x] 23 (T4,T6,X4, 25 min): Verify all handover paths use triage and preserve fallback | Files: copilot/customer_agent.py | Done when: 7, 9 and 23 pass.
- [x] 24 (T8,X2,T13, 25 min): Verify ownership and customer refund routing | Files: copilot/customer_agent.py | Done when: 12–13, 20 and 21 pass.
- [x] 25 (T9,T10,T13, 25 min): Verify detection before agent, middleware order, owner list and final footer | Files: copilot/api.py, copilot/customer_agent.py | Done when: 14–15 and 20 pass.
- [x] 26 (T1,T11, 25 min): Connect configured desk and register tickets and ticket | Files: copilot/cli.py | Done when: 24 passes without a model.
- [x] 27 (T3,T11, 25 min): Dispatch reply and status with transition errors | Files: copilot/cli.py | Done when: 25 passes after reopening.
- [x] 28 (T8,T11, 25 min): Wire approve and reject to review helpers | Files: copilot/cli.py | Done when: 26–27 pass with saved outcomes.
- [x] 29 (T12, 25 min): Complete sanitized event emission at each outcome | Files: copilot/api.py, copilot/customer_agent.py, copilot/cli.py | Done when: 19 passes for customer and staff paths with no duplicate success events.

## Verification

- [x] 30 (T1–T13,X2–X4, 20 min): Run `uv run pytest` offline without secrets | Files: tests/test_tickets.py and full suite | Done when: all planned tests and Phase 1 regressions pass without network calls.
- [x] 31 (T1–T13,X2–X4, 15 min): Review coverage and document remaining client questions for merge | Files: specs/06-tickets/spec.md, specs/06-tickets/tasks.md | Done when: all criteria are verified and outstanding questions are recorded.

Offline verification passed with 338 tests. Reopening cannot create an active duplicate. A second SKU on an active review remains in the private notes for staff clarification. The original claim remains actionable.

Merge follow-up: change the spec status from Checked to Done once the feature is merged.

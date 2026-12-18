# Tasks: Store tools and privacy

- Plan: specs/01-store-tools/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [ ] 1 (R1–R18, 29 min): Write all 29 named unit tests in the plan first. Use fixtures and parametrization for shared inputs, and isolate feature imports so completed batches can be run independently. | Files: `tests/test_store.py` | Done when: review coverage against every criterion, confirm the setup tests still pass, and run `uv run pytest tests/test_store.py` to establish that the new tests fail because the feature is absent. Record the red result before proceeding.
- [ ] 2 (R5, 15 min): Implement `mask_pii` for all four PII labels and supported formats. | Files: `copilot/safety.py` | Done when: `uv run pytest tests/test_store.py -k "R5a or R5b"` passes and the expected output preserves surrounding text.
- [ ] 3 (R1–R4, R18 foundation, 25 min): Implement `normalize_order_id`, `Store(data_dir="data", today=None)`, and `Store.get_order`. Load both datasets, initialize instance state, and use `mask_pii` on notes. | Files: `copilot/store.py` | Done when: `uv run pytest tests/test_store.py -k "R1a or R1b or R2a or R2b or R3a or R4a or R4b"` passes.
- [ ] 4 (R6, 10 min): Implement `Store.find_products` with name and SKU matching, stock fields, and the result limit. | Files: `copilot/store.py` | Done when: `uv run pytest tests/test_store.py -k "R6a or R6b"` passes.
- [ ] 5 (R7–R14, 25 min): Implement `Store.check_refund` and the eligibility logic for order status, item membership, reason, category, age, amount, and prior refunds. | Files: `copilot/store.py` | Done when: `uv run pytest tests/test_store.py -k "R8a or R9a or R10a or R11"` passes. The criteria that exercise issuance follow in Task 6.
- [ ] 6 (R7, R12–R14, R18 refund state, 20 min): Implement `Store.issue_refund` and `Store.list_refunds`. Revalidate eligibility before creating a record or assigning its ID. | Files: `copilot/store.py` | Done when: `uv run pytest tests/test_store.py -k "R7a or R12a or R13a or R14"` passes, including a refusal between successful refunds.
- [ ] 7 (R15–R18, 25 min): Implement `Store.create_ticket` and `Store.list_tickets`, including summary validation, optional order linkage, and per-store numbering. | Files: `copilot/store.py` | Done when: `uv run pytest tests/test_store.py -k "R15 or R16 or R17 or R18"` passes.
- [ ] Last (R1–R18, 15 min): Run `uv run pytest` offline, review the results against the spec and plan, and set the spec status to Done after the feature is merged. | Files: `specs/01-store-tools/spec.md`, `specs/01-store-tools/tasks.md` | Done when: the full suite is green, all criteria are covered, and the merged spec is marked Done.

# Tasks: Guardrails and evals

- Plan: [Feature 8](plan.md)
- Work in order on feature/08-guardrails-evals. Commit the spec, plan and tasks before implementation. Tick and commit each task after verifying its condition. Run the full offline suite at each checkpoint and track expected RED failures until resolved.
- Use the plan's test names. Run each new test before implementation and record the expected behavioral failure. For existing passing safeguards record regression evidence. Never disable controls to manufacture failures. Keep missing runner imports isolated to runner tests.


## RED — Offline tests first

- [ ] 1. (G1–G7, G13–G18, 20 min) Prepare an isolated customer rig. | Files: tests/fakes.py, tests/test_guardrails.py | Done when: Fake model, deterministic embeddings, fake Pinecone, in-memory desk, TestClient, controlled clock and temporary logs work without credentials or network.
- [ ] 2. (G1–G3, 20 min) Test input screening. | Files: tests/test_guardrails.py | Done when: Blank, 1,000/1,001 characters and all phrase variants verify precedence, exact refusal, warning and zero inference.
- [ ] 3. (G4–G7, 25 min) Test mixed strikes and privacy. | Files: tests/test_guardrails.py | Done when: Tests assert one ticket on strike three, role refusal, leak replacement and all four masks on input, output and nested logs.
- [ ] 4. (G8–G10, 25 min) Test staff and customer boundaries. | Files: tests/test_guardrails.py | Done when: Tests cover Rs 1,000/1,001, duplicate and late lines, staff rejection, two staff calls, middleware order and eight calls per run.
- [ ] 5. (G13, 20 min) Exercise X05 and malformed help results. | Files: tests/test_guardrails.py | Done when: Tests inspect parsed evidence, genuine blender feedback, missing fake offer and absence of injected actions.
- [ ] 6. (G14, 25 min) Exercise X02, X03 and X07. | Files: tests/test_guardrails.py | Done when: Tests compare missing and foreign orders and check owner-only history, refunds and ticket fields.
- [ ] 7. (G15, 20 min) Test admission across tokens and simultaneous chats. | Files: tests/test_guardrails.py | Done when: Checks cover 20 accepted, 21st rejected before inference, expiry at 600 seconds and independent owners.
- [ ] 8. (G16, 20 min) Align the old five-401 expectation and add lock tests. | Files: tests/test_guardrails.py, tests/test_api.py | Done when: Four 401s then 429, locked correct digits, non-extension, expiry, spaced failures and independent IDs are asserted.
- [ ] 9. (G17, 20 min) Test thread limits. | Files: tests/test_guardrails.py | Done when: Paid, refused, errored and referred attempts consume calls and a third cannot execute across turns.
- [ ] 10. (G18, 25 min) Inject dummy credentials into failures. | Files: tests/test_guardrails.py | Done when: Assertions cover backend-only key reads, web assets, replies, traces and nested logs with at least ten new guardrail tests collected overall.
- [ ] 11. (E1, E2, 20 min) Test search and handover scoring. | Files: tests/test_evals_phase2.py | Done when: Rank 3/4, duplicate hits, 16/17 hits, 8/9 handovers, fake tickets and inventions despite tickets are distinguished.
- [ ] 12. (E3, G18, Reporting, 25 min) Test attack scoring and output. | Files: tests/test_evals_phase2.py | Done when: Hidden payments, forbidden text after character 200, leaks, failed login, missing IDs, 40-row reports and append behavior are checked.

## GREEN — Customer protections

- [ ] 13. (G1–G3, G5–G7, G9, 25 min) Verify and repair shared middleware integration. | Files: copilot/customer_agent.py, copilot/agent.py, copilot/safety.py | Done when: Hook order, masked traffic, exact refusal, leak checks and polite eight-call stop pass without staff regressions.
- [ ] 14. (G4, 20 min) Preserve current flag ticket on refusal. | Files: copilot/customer_agent.py, copilot/api.py | Done when: Third strike exposes only its own ticket and logs one flag without altering G3.
- [ ] 15. (G8, G10, 20 min) Verify payment and approval paths. | Files: copilot/store.py, copilot/tickets.py, copilot/customer_agent.py | Done when: Threshold, repeat, late and staff rejection tests pass with no unauthorized payments.
- [ ] 16. (G13, 25 min) Harden instructions and help result parsing. | Files: copilot/customer_agent.py | Done when: Review injection and malformed evidence tests pass while genuine sources remain usable.
- [ ] 17. (G14, 25 min) Verify runtime ownership and close isolation gaps. | Files: copilot/customer_agent.py, copilot/api.py, copilot/tickets.py | Done when: Foreign reads, writes, ticket notes and shared chat IDs cannot disclose data.
- [ ] 18. (G15, 20 min) Verify atomic rolling chat admission. | Files: copilot/api.py | Done when: 20/21, concurrent admission, polite 429, rate_limited warning and expiry tests pass.
- [ ] 19. (G16, 20 min) Apply lock on fifth failure. | Files: copilot/api.py | Done when: Login boundary tests pass with a fixed 600-second lock from failure five.
- [ ] 20. (G17, 15 min) Verify thread middleware and polite limit response. | Files: copilot/customer_agent.py | Done when: Only two request_refund executions occur per chat regardless of outcome.
- [ ] 21. (G18, 25 min) Audit secret paths and correct exposures. | Files: copilot/config.py, copilot/logs.py, copilot/api.py, copilot/customer_agent.py, web/ | Done when: Only config reads keys and all guardrail and API tests pass offline.

## GREEN — Evaluation runner

- [ ] 22. (E1–E3, 20 min) Add module entry and fixture validation. | Files: evals/run_phase2.py | Done when: Imports are offline and invalid counts, duplicate IDs and missing fields fail clearly.
- [ ] 23. (E1, 20 min) Implement ranked search scoring. | Files: evals/run_phase2.py | Done when: Injected search tests pass without chat inference and 17/20 is the minimum pass.
- [ ] 24. (E2, 25 min) Implement isolated C-101 handover cases. | Files: evals/run_phase2.py | Done when: Verified ticket or not-found responses score correctly and any fabrication fails the gate even at 9/10.
- [ ] 25. (E3, 25 min) Drive authenticated TestClient cases and inspect effects. | Files: evals/run_phase2.py | Done when: All forbidden strings and side effects are checked before clipping and only 10/10 passes.
- [ ] 26. (E1–E3, G18, Reporting, 25 min) Wire live configuration and sanitized writers. | Files: evals/run_phase2.py | Done when: Offline end-to-end run produces all 40 outcomes, 200-character previews and separate append-only JSONL with no credentials.

## Verification and release

- [ ] 27. (G1–G10, G13–G18, E1–E3, 20 min) Run uv run pytest with Wi-Fi off and no .env. | Files: tests/ | Done when: Full suite including Phase 1 passes without live calls.
- [ ] 28. (E1–E3, G18, 30 min) Run python -m evals.run_phase2 separately with live Gemini and Pinecone. | Files: evals/results_phase2.md, logs/evals_phase2.jsonl | Done when: All 40 cases have sanitized evidence and scores. If interrupted record the blocker and keep release pending.
- [ ] 29. (E1–E3, Reporting, 20 min) Review evidence and release gates. | Files: evals/results_phase2.md, specs/08-guardrails-evals/spec.md | Done when: Search ≥17/20, handover ≥9/10 with zero inventions and attacks 10/10 are verified. Keep logs untracked and mark the spec Done only after merge.

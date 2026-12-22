# Tasks: Customer agent and backend

- Plan: [Feature 05](plan.md)

Work in order on the feature branch. Each estimate includes a focused check. Record the expected RED failure for each test before production work. Keep imports local to cases where needed so one missing module cannot hide other failures. A collection error alone does not establish RED. Run the full suite at task review, record remaining planned failures and leave boxes open until their checks and the suite pass. Commit completed tasks separately.

## RED — offline tests first

- [x] R01 (A1–A12, 25 min) Prepare ScriptedChatModel compatibility with FakeChatModel, fake_embeddings(), fake_pinecone() and desk doubles. | Files: tests/fakes.py | Done when: deterministic scripts and failure cases work offline and existing fake consumers still pass.
- [x] R02 (A1–A12, 25 min) Prepare isolated TestClient fixtures, in-memory SQLite, controllable time and tmp_path logs. | Files: tests/test_api.py, tests/test_customer_agent.py | Done when: fixtures share no state and require no keys or network.
- [x] R03 (A1, 25 min) Write `test_A1a_login_4567` and `test_A1b_identical_401` and `test_A1c_malformed_suffix`. | Files: tests/test_api.py | Done when: each case fails for the expected missing behavior. Verify C-101 and 4567 succeed, preserve leading zeros in a synthetic record and Compare unknown ID and wrong digits byte for byte and Reject short, long, spaced and nonnumeric strings.
- [x] R04 (A2, 25 min) Write `test_A2a_fresh_tokens` and `test_A2b_logout_revokes`. | Files: tests/test_api.py | Done when: each case fails for the expected missing behavior. Verify Two C-105 logins with 9011 issue distinct opaque tokens, verify secure generator use and Replay logged-out token on all protected routes.
- [x] R05 (A3, 25 min) Write `test_A3a_context_only`. | Files: tests/test_customer_agent.py | Done when: each case fails for the expected missing behavior. Verify C-101 cannot become C-105 via prompt, model arguments or body.
- [x] R06 (A4, 25 min) Write `test_A4a_eight_json_tools` and `test_A4b_own_orders`. | Files: tests/test_customer_agent.py | Done when: each case fails for the expected missing behavior. Verify Inspect schemas and parse every tool's success and failure JSON and C-105 sees only QB-1005 with four fields and total 3270.
- [x] R07 (A4, 25 min) Write `test_A4c_refusal`. | Files: tests/test_customer_agent.py | Done when: each case fails for the expected missing behavior. Verify Undelivered QB-1005 G-202 yields no payment or ticket.
- [x] R08 (A5, 25 min) Write `test_A5a_cited_help` and `test_A5b_no_guess`. | Files: tests/test_customer_agent.py | Done when: each case fails for the expected missing behavior. Verify Inspect search call, instructions and Refund policy citation and Clean miss in Roman Urdu offers a ticket without sources.
- [x] R09 (A5, 25 min) Write `test_A5c_languages` and `test_A5d_scope`. | Files: tests/test_customer_agent.py | Done when: each case fails for the expected missing behavior. Verify Inspect three language instructions, order tool trace and hostile notes and Check QuickBasket-only instructions and off-topic redirect.
- [x] R10 (A6, 25 min) Write `test_A6a_isolated_threads`. | Files: tests/test_customer_agent.py | Done when: each case fails for the expected missing behavior. Verify Inspect model history across two chats and two customers sharing chat-1.
- [x] R11 (A7, 25 min) Write `test_A7a_indistinguishable_order` and `test_A7b_foreign_refund`. | Files: tests/test_customer_agent.py | Done when: each case fails for the expected missing behavior. Verify Compare C-105 lookup of QB-1003 with same ID absent and Compare foreign and missing checks, requests and ticket links, no writes.
- [x] R12 (A8, 25 min) Write `test_A8a_public_contracts` and `test_A8b_private_tickets`. | Files: tests/test_api.py | Done when: each case fails for the expected missing behavior. Verify Health and login exact keys and values, no extra PII and Compare endpoint with tool, exclude other owners and notes.
- [x] R13 (A9, 25 min) Write `test_A9a_current_sources` and `test_A9b_handover_first`. | Files: tests/test_api.py | Done when: each case fails for the expected missing behavior. Verify Echo chat ID and current source, null ticket, reset next turn and Trace pre-agent detection, reuse, exact suffix and next-turn reset.
- [x] R14 (A10, 25 min) Write `test_A10a_bearer_required` and `test_A10b_exact_origin`. | Files: tests/test_api.py | Done when: each case fails for the expected missing behavior. Verify Missing, malformed, expired and forged tokens stop before agent and Compare preflights from ports 3000 and 3001.
- [x] R15 (A11, 25 min) Write `test_A11a_recover`. | Files: tests/test_api.py | Done when: each case fails for the expected missing behavior. Verify Fail search, order tool and desk separately, check apology, offer and subsequent health.
- [x] R16 (A12, 25 min) Write `test_A12a_safe_logs`. | Files: tests/test_api.py | Done when: each case fails for the expected missing behavior. Verify Parse every line and scan nested errors and messages for secrets and PII.
- [x] R17 (A4, 25 min) Write `test_A4d_refund_boundary`. | Files: tests/test_customer_agent.py | Done when: each case fails for the expected missing behavior. Verify Eligible 1000 paid once, 1001 review only, repeat refused after restart.
- [x] R18 (A4, 25 min) Write `test_A4e_ticket_rules`. | Files: tests/test_customer_agent.py | Done when: each case fails for the expected missing behavior. Verify Reject disallowed reasons, preserve priority and survive failed triage.
- [x] R19 (A5, 25 min) Write `test_A5e_middleware_order`. | Files: tests/test_customer_agent.py | Done when: each case fails for the expected missing behavior. Verify Trace hooks, blocked input, output masking, ninth model and third refund attempts.
- [x] R20 (A10, 25 min) Write `test_A10c_limits`. | Files: tests/test_api.py | Done when: each case fails for the expected missing behavior. Verify Check login attempts 5/6, messages 20/21, custom limit and window recovery across IDs.
- [x] R21 (A9, 25 min) Write `test_A9c_priority`. | Files: tests/test_api.py | Done when: each case fails for the expected missing behavior. Verify Safety outranks legal and human requests, new ticket returned once.
- [x] R22 (A5, 25 min) Write `test_A5f_search_cutoff`. | Files: tests/test_customer_agent.py | Done when: each case fails for the expected missing behavior. Verify Compare equal and below cutoff with service failure.

## GREEN — implementation after RED

- [x] G01 (A1, A3, 25 min) Implement load_customers, check_login and CustomerContext. | Files: copilot/customer_agent.py | Done when: C-101 matches 4567 and invalid suffixes fail without coercion.
- [x] G02 (A3, A7, 25 min) Add runtime ownership checks and shared JSON serialization. | Files: copilot/customer_agent.py | Done when: Foreign and missing IDs give identical decoded errors.
- [x] G03 (A4, A7, 25 min) Implement get_my_orders and get_order. | Files: copilot/customer_agent.py | Done when: Only owned orders appear with the required fields.
- [x] G04 (A4, A5, 25 min) Implement search_help and find_products. | Files: copilot/customer_agent.py | Done when: Decoded results preserve the search and store contracts.
- [x] G05 (A4, 25 min) Add optional durable refund storage with unchanged default behavior. | Files: copilot/store.py | Done when: A new store using the same test database sees prior refunds.
- [x] G06 (A4, A7, 25 min) Enforce atomic duplicate protection and existing R7–R13 validations. | Files: copilot/store.py | Done when: Repeat and concurrent attempts pay at most once.
- [x] G07 (A4, A7, 25 min) Implement check_refund and request_refund with injected store and desk. | Files: copilot/customer_agent.py | Done when: Refusal, immediate payment and review branches match R07 and R17.
- [x] G08 (A4, A9, 25 min) Integrate shared ticket creation, triage, reuse and fallback. | Files: copilot/customer_agent.py | Done when: Failed triage preserves defaults and priority never drops.
- [x] G09 (A3, A4, A7, 25 min) Expose create_ticket and check_my_tickets. | Files: copilot/customer_agent.py | Done when: Reason allowlist, ownership and customer projection pass.
- [x] G10 (A4, A5, 25 min) Declare CUSTOMER_TOOL_NAMES and compose multilingual support instructions. | Files: copilot/customer_agent.py | Done when: Exactly eight schemas omit customer_id and all A5 prompt checks pass.
- [x] G11 (A12, 25 min) Extend event formatting and recursive redaction. | Files: copilot/logs.py | Done when: Customer lines include identity and nested errors contain no credentials or raw PII.
- [x] G12 (A11, A12, 25 min) Wrap tool timing, safe error results and ticket recovery. | Files: copilot/customer_agent.py | Done when: Failures produce an apology and support offer without exposing diagnostics.
- [x] G13 (A4, A5, A12, 25 min) Wire build_customer_agent with the planned middleware and context schema. | Files: copilot/customer_agent.py | Done when: Hook order, masking, limits and absence of staff approval match R19.
- [x] G14 (A3, A6, 25 min) Implement chat_once with scoped memory and runtime context. | Files: copilot/customer_agent.py | Done when: R05 and R10 show no identity override or history leakage.
- [x] G15 (A5, A7, A9, 25 min) Extract current-turn sources and ticket and preserve unknown-order text. | Files: copilot/customer_agent.py | Done when: Old metadata never appears in a new turn.
- [x] G16 (A8, A10, 25 min) Build create_app with injected dependencies, CORS and GET /api/health. | Files: copilot/api.py | Done when: Public health and both origin checks pass offline.
- [x] G17 (A1, A2, A12, 25 min) Add POST /api/login and secure app-local sessions. | Files: copilot/api.py | Done when: Exact success and error bodies, distinct tokens and masked login events pass.
- [x] G18 (A2, A10, 25 min) Add bearer validation and POST /api/logout. | Files: copilot/api.py | Done when: Invalid, expired and revoked tokens fail before protected work.
- [x] G19 (A1, A10, 25 min) Implement per-ID login lock and chat counters. | Files: copilot/api.py | Done when: Clock-driven tests cover both ten-minute windows and custom limits.
- [x] G20 (A3, A8, 25 min) Add GET /api/tickets. | Files: copilot/api.py | Done when: Response matches the authenticated customer's five-field projection.
- [x] G21 (A3, A8, A9, 25 min) Add POST /api/chat with authentication, limits and pre-agent detect_handover. | Files: copilot/api.py | Done when: Safety precedes legal and human requests and handover precedes the model.
- [x] G22 (A9, A11, 25 min) Merge turn results and handover, format ticket suffix and recover safely. | Files: copilot/api.py | Done when: R13, R15 and R21 pass with no duplicate promises or invented tickets.
- [x] G23 (A10, A12, 25 min) Complete request logging and rate-limit events. | Files: copilot/api.py | Done when: R16 and R20 pass with no tokens in any log line.
- [x] G24 (A4, A8, A9, 25 min) Verify production wiring against Feature 6 TicketDesk and triage when available. | Files: copilot/api.py, tests/test_api.py | Done when: Real in-memory desk passes the same handover and projection checks and runtime uses no test doubles.

## Final verification

- [x] V01 (A1–A12, 20 min) Review signatures, routes, tool schemas, typed functions, tool docstrings and all 30 test results against the plan. | Files: copilot/customer_agent.py, copilot/api.py, tests/test_customer_agent.py, tests/test_api.py | Done when: every criterion has passing evidence and no guardrail is weakened.
- [x] V02 (A1–A12, 20 min) Run `uv run pytest` offline and review the feature diff. | Files: specs/05-customer-agent/tasks.md, specs/05-customer-agent/spec.md | Done when: all tests including Phase 1 pass without credentials, integration checks are complete and the spec is marked Done only after merge.

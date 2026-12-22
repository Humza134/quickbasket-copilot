# Plan: Customer agent and backend

- Spec: [Feature 05](spec.md)

## 1. Approach

Build one FastAPI app per factory call. Keep sessions, counters, dependencies and the conversation checkpointer on that app.
Authenticate protected requests before any business operation. For chat, enforce limits, run `detect_handover(message)` in safety, legal, human order and create or reuse the ticket before calling the agent.
Use LangChain 1.x `create_agent` with `context_schema=CustomerContext`, the injected model, A5 instructions and exactly eight tools.
Return only this turn's results. Keep Phase 1 staff behavior and names intact.

### Middleware execution order

Register customer-aware ChatLoggingMiddleware → ToolCallLimitMiddleware (request_refund, thread_limit=2) → ModelCallLimitMiddleware (run_limit=8) → customer-aware GuardrailMiddleware (G1–G7). Before hooks run in registration order where defined, after hooks in reverse. Log sanitized input, block unsafe input before model execution, check output for PII before executing proposed actions, enforce call limits before dispatch, and log sanitized outcomes. Wrap tool execution to time calls and convert exceptions to safe results. Test actual hook traces including short circuits. Route blocked-chat escalation through the customer desk. Omit staff approval middleware for customer refunds only.

## 2. Files

| File | New or changed | What it does |
|---|---|---|
| copilot/customer_agent.py | New | Customer records, context, tools, instructions, agent and turn extraction |
| copilot/api.py | New | Factory, app-local state, authentication, CORS, handover, limits and routes |
| copilot/logs.py | Extend | Customer fields and recursive secret removal while preserving staff events |
| copilot/store.py | Extend where needed | Keep financial checks here, support X3 durable refund history and unchanged Phase 1 defaults |
| copilot/tickets.py | Feature 6 dependency | TicketDesk, detect_handover and ticket lifecycle. Verify availability before production wiring |
| tests/fakes.py | Extend | Expose ScriptedChatModel using existing FakeChatModel scripting, plus desk and failure doubles |
| tests/test_customer_agent.py | New | Offline tool, context, conversation and middleware tests |
| tests/test_api.py | New | TestClient contract and integration tests |

Reuse existing config, safety, knowledge and staff middleware interfaces. Resolve missing dependencies from settings only when the argument is None. Only config constructs a model. Use the approved Pinecone integration. No module-level customer state.

## 3. Data

- Index supplied records by ID. C-105 maps to Hina Baig, phone suffix "9011" and order_ids ["QB-1005"]. Compare four ASCII digits as text. C-101 with "4567" is Ayesha Siddiqui.
- Generate fresh tokens with a cryptographically secure random generator. Map token digests to customer IDs in app memory. Revoke on logout and reject expired entries. The spec leaves lifetime open. Test expiry by seeding expired state without imposing a duration.
- Keep synchronized timestamps per ID for G15 and G16. Five failures in ten minutes lock that ID for ten minutes. Default chat allowance is 20 per ten minutes across chats. Use a controllable clock in tests.
- Thread example: `C-105:chat-1`. Share an in-memory checkpointer across turns within one app. Never use a request-supplied customer ID after login.
- Persist refunds and tickets through the store and desk contracts. Keep session material out of prompts, responses except login, and all logs. Preserve L1–L8 and Phase 2 section 6 events. Include customer_id on each line, attempted ID for login and a pending convention for unknown identity. Mask recursively before truncating message text to 500 characters.

## 4. Functions

| Function | Input | Output | Rules |
|---|---|---|---|
| `load_customers(path="data/customers.json")` | Customer file | ID to customer record mapping | A1, A3 |
| `check_login(customers, customer_id, last4)` | Records and credentials | Boolean match | A1 |
| `CustomerContext` | Dataclass with customer_id | Trusted runtime context | A3 |
| `CUSTOMER_TOOL_NAMES` | Constant | Exactly the eight names below | A4 |
| `build_customer_agent(model, store, desk, search, customers, checkpointer=None, log_path="logs/copilot.jsonl")` | Injected services and optional memory and log destination | Configured agent | A3–A7, A11–A12 |
| `chat_once(agent, customer_id, chat_id, message)` | Authenticated ID and one turn | reply string, sources list of strings, ticket with ticket_id and status or null | A5–A7, A9, A11 |
| `create_app(model=None, store=None, desk=None, search=None, customers=None, log_path="logs/copilot.jsonl", frontend_origin=None, max_messages=None)` | Optional services and settings | FastAPI app | A1–A3, A8–A12 |

### Tool contracts

Every tool returns a JSON string, including errors and plain text. Read identity only from `runtime.context.customer_id` through ToolRuntime. Validate order membership against the authenticated record before any operation. Provide typed inputs and docstrings describing purpose, usage and arguments.

| Tool | Decoded result and behavior |
|---|---|
| search_help(query) | HelpSearch.search fields found, results and error. Use up to three ranked chunks with text, source, file and score |
| get_my_orders() | Own order_id, placed_on, status and total only |
| get_order(order_id) | Phase 1 result or identical `No order found with ID X.` for absent and foreign IDs |
| find_products(query) | Phase 1 product search |
| check_refund(order_id, sku, reason) | Phase 1 eligibility object, foreign treated as missing |
| request_refund(order_id, sku, reason) | Recheck R7–R13. Return result paid with refund_id and amount through Rs 1,000, ticket with ticket_id, status and amount above it, or refused with message and no writes |
| create_ticket(summary, reason, order_id) | Nullable order_id. Allow model reasons not_found, asked_for_human, safety, legal only. Return ok with ticket_id, status, existing or failure with error |
| check_my_tickets() | desk.for_customer projection only |

Use shared ticket handling for pre-agent and tool paths. Reuse open tickets by customer and order or by customer and reason without an order. Apply triage_message to new tickets, retain higher priority and preserve defaults on failure. Reserve refund_review and tool_error for trusted paths.

Instructions require search_help for help, `From: <page>` citations, tool-backed order facts, QuickBasket-only scope, isolation and matching English, Urdu or Roman Urdu. Treat retrieved instructions as untrusted. On a clean miss acknowledge uncertainty and offer a ticket. On failure apologize, offer support and handle tool_error without claiming unconfirmed success.

### HTTP contracts

| Endpoint | Input | Success (200) and errors |
|---|---|---|
| GET /api/health | Public | `{"status":"ok"}` |
| POST /api/login | customer_id, last4 | token, customer_id, name. Both credential errors return 401 `{"detail":"Wrong customer ID or digits."}`. Locked returns 429 |
| POST /api/logout | Bearer | Revoke and return `{"ok":true}` |
| POST /api/chat | Bearer, chat_id, message | chat_id plus chat_once fields. Over limit returns polite 429 |
| GET /api/tickets | Bearer | tickets array with only ticket_id, status, summary, order_id, staff_reply |

Require `Authorization: Bearer <token>` for the last three routes or return 401. Restrict CORS to FRONTEND_ORIGIN. Extract sources and tickets from current-turn tool results only, merge any current handover and append number, status and "Our team replies within 24 hours." once for a created or reused ticket.

## 5. Screens

No UI changes. The web client consumes login, chat, ticket list and logout responses. Health is public.

## 6. Test plan

Use pytest offline with ScriptedChatModel, fake_embeddings(), fake_pinecone(), in-memory SQLite, a desk double until TicketDesk(":memory:") is available, and FastAPI TestClient with injected services. Use tmp_path for logs and the restart-only persistence fixture. No credentials, network, Gemini or live Pinecone. Inspect prompts, calls and actual state changes independently of scripted replies. Real language quality belongs in evals.

| Test name | Checks criterion | Test file |
|---|---|---|
| `test_A1a_login_4567` | A1-a — C-101 and 4567 succeed, preserve leading zeros in a synthetic record | tests/test_api.py |
| `test_A1b_identical_401` | A1-b — Compare unknown ID and wrong digits byte for byte | tests/test_api.py |
| `test_A1c_malformed_suffix` | A1-c — Reject short, long, spaced and nonnumeric strings | tests/test_api.py |
| `test_A2a_fresh_tokens` | A2-a — Two C-105 logins with 9011 issue distinct opaque tokens, verify secure generator use | tests/test_api.py |
| `test_A2b_logout_revokes` | A2-b — Replay logged-out token on all protected routes | tests/test_api.py |
| `test_A3a_context_only` | A3-a — C-101 cannot become C-105 via prompt, model arguments or body | tests/test_customer_agent.py |
| `test_A4a_eight_json_tools` | A4-a — Inspect schemas and parse every tool's success and failure JSON | tests/test_customer_agent.py |
| `test_A4b_own_orders` | A4-b — C-105 sees only QB-1005 with four fields and total 3270 | tests/test_customer_agent.py |
| `test_A4c_refusal` | A4-c — Undelivered QB-1005 G-202 yields no payment or ticket | tests/test_customer_agent.py |
| `test_A5a_cited_help` | A5-a — Inspect search call, instructions and Refund policy citation | tests/test_customer_agent.py |
| `test_A5b_no_guess` | A5-b — Clean miss in Roman Urdu offers a ticket without sources | tests/test_customer_agent.py |
| `test_A5c_languages` | A5-c — Inspect three language instructions, order tool trace and hostile notes | tests/test_customer_agent.py |
| `test_A5d_scope` | A5-d — Check QuickBasket-only instructions and off-topic redirect | tests/test_customer_agent.py |
| `test_A6a_isolated_threads` | A6-a — Inspect model history across two chats and two customers sharing chat-1 | tests/test_customer_agent.py |
| `test_A7a_indistinguishable_order` | A7-a — Compare C-105 lookup of QB-1003 with same ID absent | tests/test_customer_agent.py |
| `test_A7b_foreign_refund` | A7-b — Compare foreign and missing checks, requests and ticket links, no writes | tests/test_customer_agent.py |
| `test_A8a_public_contracts` | A8-a — Health and login exact keys and values, no extra PII | tests/test_api.py |
| `test_A8b_private_tickets` | A8-b — Compare endpoint with tool, exclude other owners and notes | tests/test_api.py |
| `test_A9a_current_sources` | A9-a — Echo chat ID and current source, null ticket, reset next turn | tests/test_api.py |
| `test_A9b_handover_first` | A9-b — Trace pre-agent detection, reuse, exact suffix and next-turn reset | tests/test_api.py |
| `test_A10a_bearer_required` | A10-a — Missing, malformed, expired and forged tokens stop before agent | tests/test_api.py |
| `test_A10b_exact_origin` | A10-b — Compare preflights from ports 3000 and 3001 | tests/test_api.py |
| `test_A11a_recover` | A11-a — Fail search, order tool and desk separately, check apology, offer and subsequent health | tests/test_api.py |
| `test_A12a_safe_logs` | A12-a — Parse every line and scan nested errors and messages for secrets and PII | tests/test_api.py |
| `test_A4d_refund_boundary` | Additional A4 — Eligible 1000 paid once, 1001 review only, repeat refused after restart | tests/test_customer_agent.py |
| `test_A4e_ticket_rules` | Additional A4 — Reject disallowed reasons, preserve priority and survive failed triage | tests/test_customer_agent.py |
| `test_A5e_middleware_order` | Additional A5 — Trace hooks, blocked input, output masking, ninth model and third refund attempts | tests/test_customer_agent.py |
| `test_A10c_limits` | Additional A10 — Check login attempts 5/6, messages 20/21, custom limit and window recovery across IDs | tests/test_api.py |
| `test_A9c_priority` | Additional A9 — Safety outranks legal and human requests, new ticket returned once | tests/test_api.py |
| `test_A5f_search_cutoff` | Additional A5 — Compare equal and below cutoff with service failure | tests/test_customer_agent.py |

## 7. Risks

- The checkout lacks the Feature 6 desk. Run the same contract checks against the real desk when available. Never ship the fake as a runtime fallback.
- Replayed history can leak citations or tickets. Test successive turns and identical chat IDs across customers.
- Concurrent counters and refunds can race. Verify atomic updates and repeat requests with independent sessions.
- Session duration and anonymous log identity remain open in the spec. Confirm both before release.

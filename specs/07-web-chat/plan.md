# Plan: Customer web chat

- Spec: [Feature 07](spec.md)

## 1. Approach

Serve vanilla HTML, CSS and JavaScript from the existing FastAPI application with no build step.
Resolve web/ relative to the project root using the API module location. Return the entry page at GET / and mount only web/ at /static.
Keep the existing API routes, authentication, CORS settings and middleware order unchanged. Static requests bypass the agent.
Use one same-origin request helper and one in-memory session per page. Test routes offline and verify interactions against the checklist in [tasks.md](tasks.md).

## 2. Files

| File | New or changed | What it does |
|---|---|---|
| copilot/api.py | Changed | Register the entry page and static mount inside create_app without changing its signature. |
| web/index.html | New | Provide labeled forms, chat history, live status region, navigation and ticket drawer. Reference /static/style.css and /static/app.js. |
| web/style.css | New | Size the scrolling transcript and drawer, wrap citations and actions, and adapt to the visible phone viewport. |
| web/app.js | New | Handle requests, session transitions, safe text rendering and event binding. |
| tests/test_web.py | New | Exercise the served page, asset URLs and isolation with FastAPI TestClient. |

## 3. Data

| Exchange | Request | Response and use |
|---|---|---|
| POST /api/login | customer_id C-101 and last4 “4567” as strings | Discard digits after submission. Keep token, customer_id and name in memory. |
| POST /api/chat | chat_id chat-1 and message “What is your delivery fee?” | Match chat_id, append reply and attach sources such as “Delivery times and fees › Delivery fee” and optional ticket (ticket_id T-0001, status open). |
| GET /api/tickets | No customer parameter | Read tickets with ticket_id, status, summary, optional order_id and staff_reply. Refresh on every open. |
| POST /api/logout | No body | Expect ok true. Clear local data even on failure. |

Send the bearer header only on the last three routes. Never use the displayed ID for authorization. Keep the draft, ordered turns, active chat ID, ticket list and pending request identifiers in page memory. Reload starts signed out. No new database or browser persistence.

## 4. Functions

| Function | Input | Output | Rules |
|---|---|---|---|
| request | Known relative route, method, optional fields | Parsed response or distinct credential, expiry, throttle, timeout or transport error | W1, W2, W5, W7, W8 |
| login | Trimmed ID and four digits | Signed-in view or uniform credential error | W1 |
| sendMessage | Draft or fixed handover phrase | One pending turn, then a reply or recoverable error | W2, W6 |
| renderTurn | Speaker, text, sources, ticket | Text nodes, ordered citation chips and optional status card | W2–W4, W8 |
| openTickets | Current session | Refreshed drawer with active and past groups, empty or retry state | W5 |
| newChat | Current session | Fresh random UUID and cleared chat state | W7 |
| logout / clearSession | Current session or protected 401 | Revoke on explicit logout, invalidate pending work, wipe state and return to login | W7 |

## 5. Screens

- **W1 Login.** Provide a numeric keyboard for the suffix while retaining leading zeros. Validate format locally. Use “Wrong customer ID or digits.” for either 401. Distinguish lockout from connectivity failure.
- **W2 Chat.** Scroll to the latest labeled turn. Route Enter and Send through one guard for blank input, the 1,000-character limit and pending requests. Disable Send and handover while “typing...” is visible. Restore controls on completion. Preserve failed drafts.
- **W3–W4 Answers.** Place source chips below their own reply. Show a badge for each returned ticket number and status. Preserve “Our team replies within 24 hours.” once, including for reused tickets. Omit absent metadata.
- **W5 My tickets.** Open a scrollable drawer, show staff replies or “No staff reply yet” and return focus to the opener on close. Preserve the conversation and draft.
- **W6 Talk to a person.** Submit the button label through the normal chat flow without consuming the draft. Existing backend detection selects asked_for_human before the agent runs.
- **W7 Controls.** New chat retains login and saved tickets. Log out hides private views immediately and attempts revocation before discarding the token. Report unconfirmed revocation on failure.
- **W8 Layout.** Use flexible widths, wrapping actions, long-word breaks and a vertically scrollable history. Keep the composer reachable with the keyboard open from 320 CSS pixels upward.

## 6. Test plan

Use FastAPI TestClient with injected fake chat model, fake embeddings, in-memory Pinecone substitute, in-memory SQLite, sample customers and temporary logs. No network, keys or live providers. Verify expected failures before implementation.

| Test name | Checks criterion | Test file |
|---|---|---|
| test_W8_a_root_html | GET / returns 200 text/html with login labels and both local asset references | tests/test_web.py |
| test_W8_a_static_assets | Follow each referenced URL and check 200, nonempty content and CSS or JavaScript media type | tests/test_web.py |
| test_W8_a_route_isolation | Missing asset and /static/.env return 404. GET /api/health still returns JSON with status ok | tests/test_web.py |
| Manual scenarios named by criterion | All 23 spec scenarios, including browser behavior that TestClient cannot execute | specs/07-web-chat/tasks.md |

## 7. Risks

- Delayed responses can expose a previous conversation. Invalidate the session or chat generation on transitions and check it before applying results, errors or cleanup.
- A lost response may hide a successful ticket creation. Mark delivery unconfirmed, avoid automatic retries and direct customers to My tickets.
- Untrusted text can inject markup. Use text-only DOM updates and inspect network activity for unexpected requests.
- Static mounting can expose unrelated files or mask API routes. Restrict the mount to web/ and run the isolation test.

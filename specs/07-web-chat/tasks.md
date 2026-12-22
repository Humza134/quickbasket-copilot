# Tasks: Customer web chat

- Plan: [Feature 07](plan.md)

Work in order. Commit the planning documents before tests or implementation. Tick each item only after its check passes and commit each completed task. Split work that would exceed 30 minutes.

## Tests first

Initial check: all 23 scenarios mapped. UI blocked by missing page and assets (404).

- [x] 01 (W8, 25 min) Write the three named TestClient tests from the plan in tests/test_web.py with offline fixtures. **Done when** the new page and asset assertions fail because serving is absent, fixtures load successfully and the API health check passes.
- [x] 02 (W1–W8, 15 min) Review the manual scenarios below against spec.md before UI work. **Done when** each criterion has a named check and the missing UI is recorded as the initial blocker.

## Implementation

- [x] 03 (W1, W8, 25 min) Create web/index.html with login labels and local references plus initial web/style.css and web/app.js for layout and view selection. **Done when** both referenced assets exist, are nonempty and use no external dependencies.
- [x] 04 (W8, 20 min) Serve GET / and mount /static in copilot/api.py. **Done when** uv run pytest tests/test_web.py passes with the existing API routes intact.
- [x] 05 (W1, W7, W8, 25 min) Add the same-origin request helper and memory-only session in web/app.js. **Done when** protected calls carry bearer authorization, login omits it and HTTP errors are distinguishable from connection failures.
- [x] 06 (W1, 25 min) Wire login validation and feedback in web/index.html and web/app.js. **Done when** valid credentials open chat, leading zeros survive and both credential failures look identical.
- [x] 07 (W2, W7, 25 min) Build the scrolling conversation, fresh chat ID, composer and labeled turns in web/index.html, web/style.css and web/app.js. **Done when** two messages share an ID and history, and blank or oversized input stays local.
- [x] 08 (W2, 20 min) Guard submission and recover from failures in web/app.js. **Done when** pending, throttled and disconnected sends pass W2-a, W2-c and W2-d below.
- [x] 09 (W3, W4, W8, 25 min) Add text-only source chips and ticket badges in web/app.js and web/style.css. **Done when** metadata stays with its reply and the 24-hour notice appears once.
- [x] 10 (W5, 30 min) Build and connect the My tickets drawer in web/index.html, web/app.js and web/style.css. **Done when** each opening refreshes both ticket groups and closing preserves the draft.
- [x] 11 (W6, 15 min) Connect Talk to a person in web/index.html and web/app.js. **Done when** one tap submits the fixed phrase once and retains unsent text.
- [x] 12 (W7, 20 min) Add New chat and stale-response protection in web/index.html and web/app.js. **Done when** a fresh ID replaces the old one without losing login or tickets and old replies stay hidden.
- [x] 13 (W7, 25 min) Implement logout, expiry and cleanup in web/index.html and web/app.js. **Done when** explicit logout requests revocation and all exit paths clear private state, including on Back.
- [x] 14 (W8, 25 min) Refine phone and desktop layouts in web/style.css. **Done when** controls, drawer and long text fit at 320, 390 and 1280 CSS pixels.

## Manual UI verification checklist

Use the local FastAPI app at http://localhost:8000/ with fictional customers and isolated test data. Use controlled backend responses for delays, expiry, ticket states and rate limits. Use browser network controls for disconnects. Reset fixtures between independent cases. Record failures by criterion without credentials or tokens.

- [x] W1-a (5 min) Submit C-101 and 4567. **Done when** Ayesha reaches a fresh empty conversation.
- [ ] W1-b (5 min) Try C-101 with 0000 and unknown C-999 with 4567. **Done when** both stay on login with “Wrong customer ID or digits.”
- [x] W1-c (5 min) Try 123, 12a4 and 0042. **Done when** only 0042 is submitted and retains both zeros.
- [ ] W1-d (10 min) Fail five times for one ID within ten minutes and retry. **Done when** the 429 explains the ten-minute wait without revealing account existence.
- [ ] W2-a (10 min) Ask “What is your delivery fee?” and repeat Send and Enter during a delay. **Done when** one request runs, Send is disabled, “typing...” appears then clears and the next turn retains history and ID.
- [ ] W2-b (5 min) Submit spaces, 1,001 and 1,000 nonblank characters. **Done when** only the last input sends and rejected inputs receive explanations.
- [ ] W2-c (10 min) Send message 21 after 20 in ten minutes, including a New chat. **Done when** 429 leaves a draft, usable controls and wait guidance without a typing indicator.
- [ ] W2-d (10 min) Disconnect during a send and repeat with a timeout and server error. **Done when** delivery is marked unconfirmed, text is recoverable, no replay occurs and ticket checks are suggested.
- [ ] W3-a (5 min) Follow the Rs 150 delivery answer with an uncited reply. **Done when** “Delivery times and fees › Delivery fee” appears only under the first answer.
- [ ] W4-a (5 min) Return open refund ticket T-0001 twice, then no ticket. **Done when** each ticket reply shows the same number, status and one “Our team replies within 24 hours.” notice and the final reply has no badge.
- [ ] W5-a (10 min) Open My tickets as C-101 with T-0001 waiting_on_customer, T-0002 closed and a separate C-102 ticket. Resolve T-0001 and reopen. **Done when** only owned tickets appear, “Your rider is on the way” is readable, status refreshes and internal notes stay hidden.
- [x] W5-b (5 min) Open an empty list with a draft in chat. **Done when** “No tickets yet” appears and closing restores the unchanged conversation and draft.
- [ ] W5-c (5 min) Disconnect during login and ticket loading. **Done when** each offers a connectivity retry without implying wrong credentials or an empty list.
- [ ] W6-a (10 min) With no matching ticket, double-tap Talk to a person during a delay. **Done when** one request creates one asked_for_human ticket confirmed in the test desk, chat and drawer, and the draft survives.
- [ ] W7-a (5 min) Start New chat after receiving a citation and T-0001. **Done when** the transcript and draft clear, the next request uses a different chat_id and T-0001 remains accessible without login.
- [ ] W7-b (10 min) Log out and try Back. **Done when** POST /api/logout succeeds, the test backend rejects the old token with 401, app storage is clear and login remains visible.
- [x] W7-c (5 min) Return 401 separately for chat and tickets. **Done when** private data clears and login explains expiry without replay.
- [ ] W7-d (5 min) Delay a reply across New chat and repeat across logout. **Done when** neither old reply appears and a saved ticket remains available after signing in.
- [ ] W7-e (5 min) Disconnect before logout, then reconnect and reload. **Done when** local sign-out warns of unconfirmed revocation and reload requires login.
- [ ] W8-a (15 min) Audit every web/ file and browser requests across W1–W7. **Done when** no API keys, embedded secrets, third-party traffic or credentials in URLs or logs are found.
- [ ] W8-b (10 min) Check login, chat and drawer at 320, 390 and 1280 CSS pixels with long replies and citations. **Done when** no horizontal scrolling is needed and Send remains reachable.
- [x] W8-c (5 min) Display a staff reply containing markup. **Done when** it appears literally without execution or resource requests.
- [ ] W8-d (5 min) Rotate a phone and open the keyboard with a draft. **Done when** the draft survives and vertical scrolling reaches all controls.

## Final verification

Offline pytest passed (344 tests). Headless Chrome exercised the UI with simulated backend responses at 320, 390 and 1280 CSS pixels. Unchecked scenarios still need full manual confirmation, including a phone keyboard and end-to-end ticket and session checks.

- [ ] 15 (W1–W8, 15 min) Run uv run pytest offline and review the checklist. **Done when** all tests pass and every manual check has passed. Mark spec.md Done only after merge.

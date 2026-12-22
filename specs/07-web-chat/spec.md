# Spec: Customer web chat

- Feature: 07 Customer web chat
- Status: Checked

## 1. Goal

Give QuickBasket customers a phone-friendly way to ask support questions, check the sources behind answers and request help from staff.
Customers can return to see what happened to a request without repeating their story.

## 2. User stories

- As a customer, I want to sign in with details I know and sign out safely on a shared phone.
- As a shopper, I want to see earlier messages, know when an answer is coming and check which policy supports it.
- As a customer who needs staff help, I want one tap to request a person and a ticket number to follow up.
- As a returning customer, I want to read current and past replies and start a separate conversation without losing tickets.

## 3. Rules

- **W1. Login.** Show labeled Customer ID and last 4 phone digits fields and a Log in button. Require a nonblank ID and exactly four digits, preserving leading zeros. Submit `customer_id` and `last4` to `POST /api/login`. Discard the digits after submission. On success use the returned token, customer ID and name for this session. For either credential failure (401), show “Wrong customer ID or digits.” without identifying a field.
- **W2. Conversation.** Show the active chat in chronological order with distinct customer and assistant labels, a message box and Send. Accept nonblank messages up to 1,000 characters (G1). Send only `chat_id` and `message` to `POST /api/chat`. Show the outgoing text once. While waiting, display “typing...” and disable Send, keyboard submission and handover. On completion remove the indicator and restore eligible controls. Append the returned `reply` to the matching conversation.
- **W3. Sources.** Directly under each answer show every returned `sources` label in order, including page title and section where supplied. Omit the list when empty. Never infer citations from prose or reuse a previous turn's sources.
- **W4. Ticket confirmation.** For every non-null `ticket`, show a card beside the relevant reply with `ticket_id` and `status`. Preserve the reply's “Our team replies within 24 hours.” Use the same presentation for an existing ticket returned by the desk. Avoid claiming a second ticket was created. A null ticket produces no card.
- **W5. My tickets.** Fetch `GET /api/tickets` each time the view opens. Show all active (open, in_progress, waiting_on_customer) and past (resolved, closed) tickets for this session. Display only number, status, summary, optional order ID and staff reply. Show “No staff reply yet” when absent. Returning to chat preserves its history and draft.
- **W6. Talk to a person.** One tap sends “Talk to a person” as a message in the current chat, even with an empty composer. Preserve any unsent draft. The backend detects this phrase before the agent runs and hands over with reason `asked_for_human` (T4–T5). Show the W4 confirmation. No separate reason field or additional prompt is needed.
- **W7. Session controls.** New chat clears the conversation, sources, cards and draft and generates a fresh unique `chat_id`. Keep the login and saved tickets. Log out sends `POST /api/logout` with the current bearer token for revocation, clears all QuickBasket client state and storage, and redirects to login. Prevent Back or a late response from restoring private content.
- **W8. Delivery and privacy.** Serve plain HTML, JavaScript and CSS from `web/` directly through FastAPI at `GET /` with same-origin static assets and no build step. All browser requests go only to this backend. Keep keys and secrets exclusively in the backend environment. No web file contains credentials. Hold the runtime token in memory and send it only as an Authorization bearer header on protected calls. Never put credentials in URLs or logs. The session alone determines ownership. Render all message, source and ticket text as inert text. All views adapt to phone and desktop widths with readable wrapping, labeled controls and touch-accessible actions.

## 4. Acceptance criteria

- **W1-a** Given the sample customer C-101, when Ayesha submits 4567 with that ID, then login succeeds and an empty chat opens with a fresh ID.
- **W1-b** Given separate unlocked attempts, when C-101 submits 0000 or unknown C-999 submits 4567, then both see “Wrong customer ID or digits.” and remain on login.
- **W1-c** Given a populated ID, when the suffix is 123 or 12a4, then explain the four-digit format locally. Given 0042, when submitted, then all four digits reach the backend.
- **W2-a** Given Ayesha asks “What is your delivery fee?”, when the reply is delayed and she taps Send again, then one request is pending, Send is disabled and “typing...” is visible. When the reply arrives, then the indicator disappears and her next question uses the same chat ID with the first exchange still visible.
- **W2-b** Given an idle chat, when input is whitespace or 1,001 characters, then explain the limit without sending. Given 1,000 nonblank characters, when Send is tapped, then submit once.
- **W3-a** Given a reply quoting Rs 150 delivery and free delivery on items totaling Rs 5,000 or more, when the response cites “Delivery times and fees › Delivery fee”, then that label appears beneath the answer. When the next reply has no sources, then only the first answer retains its label.
- **W4-a** Given a refund review returns T-0001 with status open, when the reply appears, then its card shows T-0001 and open alongside the 24-hour reply notice. When a follow-up returns the same ticket, then the displayed number stays T-0001.
- **W5-a** Given C-101 has T-0001 waiting_on_customer with “Your rider is on the way” and T-0002 closed, when she opens My tickets, then both statuses and the reply appear, with no internal notes or C-102 tickets. When she reopens after staff resolve T-0001, then it shows resolved.
- **W5-b** Given a successful empty ticket list, when My tickets opens, then show “No tickets yet” and a way back to the unchanged chat.
- **W6-a** Given C-101 has no matching open ticket, when she taps Talk to a person twice before the response, then one chat request triggers one asked_for_human handover and its returned ticket appears in chat and My tickets.
- **W7-a** Given chat-1 contains a cited reply and T-0001, when New chat is tapped, then the history and composer are empty, the next send uses a different ID with the same session and My tickets still lists T-0001.
- **W7-b** Given an authenticated session, when logout succeeds, then the former token receives 401 on a ticket request, client storage is clear and Back reveals no chat.
- **W7-c** Given an expired token, when chat or tickets returns 401, then clear private state, explain that sign-in is required and show login without replaying the request.
- **W8-a** Given FastAPI is running without a frontend build, when a reviewer loads / and exercises W1–W7, then every request stays on that origin and inspection of web files finds no keys or secrets.
- **W8-b** Given 320 and 390 CSS pixel phone widths and a 1280 pixel desktop, when a long citation or staff reply appears, then all views fit without horizontal scrolling and the composer and Send remain reachable with the phone keyboard open.
- **W8-c** Given a staff reply containing HTML markup, when displayed, then the markup is visible as text and triggers no script or resource request.

## 5. Edge cases

- **W1-d** Given five failed attempts for one ID in ten minutes, when the backend returns 429 during the ten-minute lock, then show a neutral wait-and-retry message without confirming account existence.
- **W2-c** Given 20 messages in ten minutes at the default limit, when message 21 receives 429, then remove “typing...”, retain the draft and ask the customer to wait. New chat does not reset the customer limit.
- **W2-d** Given a disconnect, timeout or server failure during send, when delivery is uncertain, then mark the turn unconfirmed, restore controls and preserve the text. Never retry automatically. Suggest checking My tickets before repeating a handover or refund request.
- **W5-c** Given a connection failure, when login or ticket loading fails, then show a connectivity error with retry, distinct from invalid credentials or an empty list.
- **W7-d** Given a pending request, when the customer starts a new chat or signs out, then ignore late results for the old conversation or session. A ticket already saved remains available on the next authenticated fetch.
- **W7-e** Given logout cannot reach the backend, when the request fails, then clear local data and return to login anyway. Warn that server revocation could not be confirmed. Reloading the page also requires login because the token is memory-only.
- **W8-d** Given a narrow screen, when the phone rotates or the keyboard opens, then preserve the draft and allow vertical scrolling to all controls.

## 6. Not included

- Staff ticket editing, refund approval, direct model calls, live staff messaging or push notifications.
- Restoring chat history across reloads, deleting server records, offline message queues or a separate frontend server.

## 7. Questions and client answers

| Question | Client's answer |
|---|---|
| Does requesting a person open a live chat? | W6 and T9 specify a ticket with a team reply within 24 hours. |
| Should login say which detail was wrong? | A1 requires the same failure message for both. |
| Is a minimum phone width specified? | W8 specifies phone support. The 320 CSS pixel test is a project assumption. |

## 8. Change log

- v1 (2026-12-22) First specification covering W1–W8 and the Phase 2 API contract.

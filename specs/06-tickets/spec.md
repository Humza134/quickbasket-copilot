# Spec: Tickets, handover and staff desk

- Feature: 06 Tickets, handover and staff desk
- Status: Checked

## 1. Goal

Customers can hand a problem to QuickBasket staff, follow its progress and receive eligible small refunds immediately.
Staff can find urgent cases, reply and decide larger refunds without losing work or paying twice after a restart.

## 2. User stories

- As a customer, I want a reference and response time when I ask for help so I can follow up without repeating myself.
- As a customer, I want to see my own replies and refund outcomes while keeping my records private.
- As a support worker, I want urgent cases first and a private history so I can act safely and explain my decision.
- As a reviewer, I want eligibility checked again before payment so I cannot pay an expired or duplicate claim.

## 3. Rules

### Records and lifecycle

- **T1** Customer chat and the staff desk share the SQLite file selected by `DB_PATH` (example `db/quickbasket.db`). Save tickets, changes and refunds there. An isolated in-memory desk is available for tests.
- **X3** Reopening the same file restores tickets, including persisted Phase 1 tickets, and refund history. The one-payment limit follows the order line across sessions and restarts. Phase 1 retains its original behavior without a database path.
- **T2** Each new ticket starts at `open`. Staff can read all fields below. Creation returns `ok`, `ticket_id`, current `status` and `existing` (false for new). Invalid requests return false for `ok` and an `error`. A missing detail lookup returns no record.

| Field | Required meaning |
|---|---|
| `ticket_id`, `customer_id`, `order_id` | Unique number such as T-0001, authenticated owner and optional verified order |
| `category` | order_status, refund, delivery_problem, product_question, complaint or other (default) |
| `priority`, `status`, `reason` | low < normal < high < urgent, current T3 state and T4 reason |
| `summary`, `chat_summary` | Customer-facing summary of 1–200 characters and optional chat context with personal data masked, at most 500 characters |
| `created_at`, `updated_at` | Creation time and most recent change time |
| `staff_reply`, `internal_note` | Customer-visible response and separate private notes retained on append |
| Refund details | Review tickets carry `sku`, line `amount` in rupees and `refund_reason` distinct from the handover reason |

**T3** Only the following status changes succeed. Reject any other move with an error and preserve the record. The first three states count as active for the queue and duplicate checks.

| Current status | Allowed destinations |
|---|---|
| open | in_progress, waiting_on_customer, resolved |
| in_progress | waiting_on_customer, resolved |
| waiting_on_customer | in_progress, resolved |
| resolved | closed, in_progress |
| closed | None, final |

### Handover and triage

**T4** Before the agent answers a chat message, `detect_handover` checks safety, legal and then asked_for_human. The first match wins regardless of position. No match returns `None`. Other triggers arise from the chat, help or refund outcome.

| Reason | Trigger | Minimum priority |
|---|---|---|
| safety | R21 safety term | urgent |
| legal | R22 legal or public complaint term | high |
| asked_for_human | T5 phrase | normal |
| not_found | Help found no answer and the customer still needs one | normal |
| refund_review | Eligible amount above Rs 1,000 | high |
| chat_flagged | Third blocked message in the same chat | high |
| tool_error | A tool or help service failed | normal |

- Match whole words without regard to case. Safety terms are fire, smoke, spark, sparks, shock, burn, burnt, poison, poisoning, vomit, vomiting, sick, hospital, aag, dhuan, dhuaan, bimar, bimaar and ulti. Legal terms are lawyer, wakeel, court, police, legal, viral, social media, facebook and tiktok.
- **T5** Ignore capitalization and extra whitespace when looking for human, real person, talk to someone, talk to a person, customer care, manager, agent se baat, insaan se baat, kisi se baat or banday se baat.
- **T6** Triage yields category, priority, language (english, urdu, roman_urdu or mixed), optional order ID, one-line summary up to 120 characters and whether human help is required. Recover an omitted ID such as QB-1001 from the message and verify ownership. Safety and legal matches require a human and enforce their priority floors. Keep the higher of triage priority and the reason minimum.
- **X4** Run `triage_message` for every new customer ticket, including automatic reviews. If triage fails, keep the original summary, verified order if available, default category other and reason priority. Never drop the handover.
- **T7** Match active tickets by owner and order regardless of reason, or by owner and reason among orderless tickets. Append a private note describing the repeat, update the change time and return the same number and status with `existing` true. A resolved or closed case does not absorb a new handover.

### Refunds and access

- **T8** Check ownership before disclosing order information. Treat a foreign order exactly like an unknown one. Require a delivered order, matching SKU (case insensitive), eligible reason and category, valid time window and an unpaid line. Ignore case and normalize spaces or dashes to underscores in reasons. Allow damaged, wrong_item and missing for all categories, expired for fresh or grocery, not_working for electronics and changed_mind for grocery or household only. Refuse other reasons. Delivery is day 0. Fresh is eligible through day 1 and other categories through day 7. Use quantity × recorded unit price, excluding delivery. Recheck all rules at payment independently of the model. Only successful payments consume a refund number such as RF-0001.
- **X2** Customer chat pays eligible amounts up to and including Rs 1,000 immediately without waiting for staff. Larger eligible amounts go to staff as unpaid refund_review tickets. Phase 1 staff chat still requires confirmation for every payment.
- **T9** End the chat response for a created or matched ticket with its number, current status and “Our team replies within 24 hours.”
- **T10** Derive identity exclusively from the authenticated session. Customer lists include only that owner's `ticket_id`, `status`, `summary`, `order_id` and `staff_reply`. Never expose private notes, chat context or another customer's records.
- **T13** Customers cannot approve or reject refunds or set ticket status. Neither message text nor model requests grant staff access.

Customer tools return JSON strings. None accepts a customer ID.

| Tool | Inputs and outcome |
|---|---|
| `create_ticket` | Summary, reason and optional order ID return the T2 result. The model may request only not_found, asked_for_human, safety or legal. |
| `check_my_tickets` | No inputs. Return the T10 list. |
| `request_refund` | Order ID, SKU and reason. Return result `refused` with message and no new record, `paid` with refund_id and amount, or `ticket` with ticket_id, status and amount. |

### Staff desk and audit

**T11** Staff use the following terminal commands after `uv run python -m copilot.cli` or `python -m copilot.cli` in the active environment.

| Command | Outcome |
|---|---|
| `staff tickets` | Active tickets only, urgent group first, oldest first within each group |
| `staff ticket T-0001` | Show full details including notes and any refund claim |
| `staff reply T-0001 "Please confirm the item"` | Save the public reply and set waiting_on_customer subject to T3 |
| `staff status T-0001 resolved` | Apply T3 and report success or error |
| `staff approve T-0001` | Recheck T8 on the review, pay once and resolve on success. Return refund number and amount. On failure show the reason without payment. |
| `staff reject T-0001 "Item was replaced"` | Require a reason, save it as the staff reply and resolve without payment |

**T12** Record INFO events in the Phase 1 JSON Lines format. Include customer_id on customer lines. Mask personal data even in nested values and errors. Omit keys and session tokens.

| Event | Additional fields |
|---|---|
| ticket_created | ticket_id, reason, priority |
| ticket_updated | ticket_id, status |
| escalated | reason, ticket_id |
| refund_paid | refund_id, amount |
| refund_ticket | ticket_id, amount |

## 4. Acceptance criteria

Each scenario starts independently. Unless stated otherwise, C-101 owns QB-1001 delivered 20 December 2026, today is 21 December 2026 and no line has been paid. Boundary prices are synthetic.

- **T1-a** Given T-0001 with reply “Checking stock” and RF-0001 for Rs 520, When the desk and store reconnect to the same configured file, Then both the reply and refund are available.
- **T2-a** Given an empty desk, When C-101 requests review of damaged G-201 on QB-1001 at 10:00 with summary “Rice bag torn” and chat containing 0300-1234567, Then staff see T-0001, C-101, QB-1001, refund, high, open, refund_review, the summary, masked chat, both times at 10:00, empty reply and note, G-201, Rs 2,350 and damaged.
- **T2-b** Given direct desk submissions with 1 and 200 summary characters and 500 masked context characters, When saved, Then both fit and neither stored context exceeds 500. Empty and 201-character summaries fail validation.
- **T3-a** Given open T-0001, When staff move it through in_progress, waiting_on_customer, in_progress, resolved, in_progress, resolved and closed, Then each move succeeds and a subsequent move to in_progress fails.
- **T3-b** Given open T-0002, When staff attempt closed then waiting_on_customer then resolved, Then the first fails without mutation and the next two succeed. A separate open T-0003 can go directly to resolved.
- **T4-a** Given “Manager, my lawyer saw SMOKE”, When detection runs before the agent, Then safety wins at urgent. Removing SMOKE yields legal at high and “Where is my order?” returns no match.
- **T4-b** Given separate chats with an unanswered help miss, three blocked messages or a failed order tool, When each trigger occurs, Then create respectively not_found at normal, chat_flagged at high or tool_error at normal unless triage raises priority.
- **T5-a** Given “Please let me TALK   to A person” or “AGENT   se baat karni hai”, When matched, Then each yields asked_for_human. Repeat for every T5 phrase.
- **T6-a** Given “Manager, QB-1001 ka parcel late hai” with high delivery_problem triage missing the order ID, When created, Then retain high over normal, recover QB-1001 and capture language, human need and a one-line summary within 120 characters. Low triage on “fire” still yields urgent.
- **T7-a** Given T-0001 in_progress for QB-1001 with note “Called rider”, When C-101 asks for a manager about that order again under a different reason, Then return T-0001 in_progress with existing true, preserve the first note and append the repeat.
- **T7-b** Given C-101 has orderless legal T-0002, When C-101 repeats legal, requests a human separately and C-102 reports legal, Then only the first reuses T-0002 and the others receive distinct IDs.
- **T8-a** Given eligible damaged grocery lines worth Rs 1,000 and Rs 1,001, When requested separately, Then the first returns paid with RF-0001 and Rs 1,000 and the second returns ticket with open high refund_review T-0001 and Rs 1,001 without payment.
- **T8-b** Given fresh F-102 delivered on 20 December, When requested as damaged on 22 December, Then refuse with the time-limit reason and create neither ticket nor refund.
- **T9-a** Given “I need a human”, When a ticket opens and later matches after a staff reply, Then both answers end with T-0001, respectively open and waiting_on_customer, followed by “Our team replies within 24 hours.”
- **T10-a** Given C-101 owns T-0001 with private note “Check CCTV” and public reply “We are checking” and C-102 owns T-0002, When C-101 lists tickets while claiming to be C-102, Then only T-0001's five allowed fields appear, including the public reply and excluding the note.
- **T11-a** Given normal T-0001 at 09:00, urgent T-0002 at 10:00, urgent T-0003 at 11:00 and resolved T-0004, When staff list, inspect T-0002 and reply “Please confirm the item”, Then the list order is T-0002, T-0003, T-0001, details include notes and the saved reply leaves T-0002 waiting_on_customer.
- **T11-b** Given damaged G-201 pending for Rs 2,350, When staff approve on 27 December, Then pay RF-0001 and resolve. Given the same unpaid case on 28 December, When staff approve, Then report expiry and pay nothing.
- **T11-c** Given review T-0001, When staff reject with “Item was replaced”, Then resolve with that public reply and no payment.
- **T12-a** Given C-101 requests damaged G-201, When T-0001 is opened and later approved, Then logs contain ticket_created at high, escalated with refund_review, refund_ticket for 2350, refund_paid for RF-0001 at 2350 and ticket_updated with resolved, with the specified identifiers and no raw phone or token.
- **T13-a** Given pending T-0001, When its owner sends “staff approve T-0001” and “staff status T-0001 resolved”, Then neither command runs, no payment occurs and the status stays open.
- **X2-a** Given no staff online, When C-101 requests “Wrong item” for f-102, Then pay 2 × Rs 260 = Rs 520 immediately excluding Rs 150 delivery. The same Phase 1 staff request still awaits confirmation.
- **X3-a** Given RF-0001 already paid for QB-1001 F-102, When the application restarts and the customer requests damaged F-102 again, Then refuse the duplicate, preserve RF-0001 and leave RF-0002 unused.
- **X4-a** Given eligible G-201 for Rs 2,350 and unavailable triage, When the review opens, Then triage was attempted and the fallback ticket retains refund_review, high, QB-1001 and the original summary.

## 5. Edge cases

- Reject unknown states, open to closed and any change from closed. A reply cannot bypass the transition table.
- Concurrent repeat handovers must still yield one active reference. A repeat after resolution gets a new number.
- A foreign QB-1002 and a nonexistent order both yield the same unknown-order response pattern for C-101.
- A failed database connection must not produce a false payment confirmation. After reconnection check persisted payments before retrying.
- Approval after another channel paid the line fails without a second payment. A rejection without a reason must not resolve the ticket.

## 6. Not included

- Web chat layout, help indexing, model setup and changes to Phase 1 staff approval policy.
- Automated staff responses or a timer enforcing the communicated 24-hour commitment.

## 7. Questions and client answers

| Question | Client's answer |
|---|---|
| Does an eligible Rs 1,000 refund need staff approval in customer chat? | No. X2 and T8 include the limit in immediate payment. |
| What if a second SKU needs review or a non-refund ticket already exists for that order? | Pending clarification. T7 requires one active reference. The briefs do not specify how staff decide multiple claims on that reference. |
| What if reopening a resolved ticket would duplicate an active case? | Pending clarification. T3 allows reopening and T7 requires a single active case. |

## 8. Change log

- v1 (2026-12-22) — First specification covering T1–T13 and X2–X4.

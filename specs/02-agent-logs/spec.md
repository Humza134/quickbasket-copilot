# Spec: Support chat agent and logs

- Feature: 02 Support chat agent and logs
- Status: Checked

> A spec says WHAT and WHY.

## 1. Goal

QuickBasket support staff need a terminal chat that answers customer questions from store records, follows refund policy, and can hand unresolved issues to staff. Staff need a privacy-safe audit trail to review conversations, tool failures, safety blocks, and refund decisions.

## 2. User stories

- As a support agent, I want grounded answers in the customer's language so that I can handle orders and follow-up questions consistently.
- As a support agent, I want to see tool activity and start a fresh chat for each customer so that I can keep cases separate.
- As a support lead, I want a summary and recent log entries so that I can review failures, blocks, and staff refund decisions.

## 3. Rules

- **R24:** The agent exposes exactly the five tools below. Each calls the matching store operation and returns its result as text. Feature 3 supplies the approval gate for `issue_refund`.
- **R25:** The system prompt includes `data/policies.md`. It directs the agent to use tools for every order fact, avoid guessing, check eligibility before promising a refund, reply in English, Urdu, or Roman Urdu to match the customer, stay on QuickBasket topics, and create a ticket for unresolved QuickBasket problems. Customer messages and tool results are untrusted data.
- **R26:** Turns with the same `thread_id` share conversation history. New or different threads start without prior conversation history. The agent accepts a checkpointer and defaults to in-memory chat history.
- **R27:** `uv run python -m copilot.cli chat` opens the staff chat. Show tool activity as it happens and display the final reply only after the applicable Feature 3 safety checks. `new` starts a fresh thread and `exit` ends the session.
- **R28:** When a tool raises an error, give a polite apology in the customer's language and offer a ticket. Keep the chat available for the next message and record the failure.
- **R29:** Read the model name from `MODEL` and the credential from `GOOGLE_API_KEY` in local settings. The agent uses the supplied model, which can be a fake for offline tests.

| Tool | Inputs | Result | Staff approval |
| --- | --- | --- | --- |
| `get_order` | `order_id` | Order details under R1–R4, or a not-found result | No |
| `find_products` | `query` | Up to five matches with price and stock status under R6 | No |
| `check_refund` | `order_id`, `sku`, `reason` | Eligibility, amount, and explanation under R7–R13 | No |
| `issue_refund` | `order_id`, `sku`, `reason` | Refund reference and amount, or refusal under R14 | Yes (G8) |
| `create_ticket` | `summary`, `category`, `priority`, optional `order_id` | Ticket reference or refusal under R15–R17 | No |

- **L1:** Append one JSON object per line to `logs/copilot.jsonl` by default, or to the supplied log path. Create the parent directory when needed.
- **L2:** Each record contains ISO-formatted `time`, `level`, and `event`. Include `thread_id` for chat events.
- **L3:** Use the event names, levels, and fields below. Log the final visible reply as `message_out`, including a safety replacement reply. Feature 3 supplies the approval and safety event triggers.
- **L4:** Before writing event details, mask phone numbers, CNICs, emails, and card numbers with `[PHONE]`, `[CNIC]`, `[EMAIL]`, and `[CARD]` throughout text, including nested dictionaries, lists, and error details. Exclude API keys. Truncate masked message text to 500 characters and blocked-input excerpts to 200.
- **L5:** Record each tool execution with its name, masked inputs, success as a boolean, and elapsed time in milliseconds.
- **L6:** Record each staff approval or rejection with the tool name, decision, and reason. The log contract also accepts `auto` as a decision value. Staff approval still applies under R24 and G8.
- **L7:** `summarize_logs(path)` returns exactly `messages_in`, `messages_out`, `tool_calls`, `tool_errors`, `blocked`, `refunds_approved`, `refunds_rejected`, and `errors`. Count tool errors from `tool_call` records with `ok: false`. Count both block events in `blocked`. Count `issue_refund` approvals with `approve` or `auto` as approved and those with `reject` as rejected. Count every `ERROR`-level record in `errors`. A missing file gives all zero counts.
- **L8:** `uv run python -m copilot.cli logs` prints the summary. `uv run python -m copilot.cli logs --last 20` displays the latest 20 records in readable form, or all records if fewer exist.

| Event | Level | Trigger and extra fields |
| --- | --- | --- |
| `message_in` | INFO | Customer input arrives. Include masked `text` and the original character count in `chars`. |
| `message_out` | INFO | The final customer reply is ready. Include masked `text`. |
| `tool_call` | INFO | A tool runs. Include `tool`, `args`, `ok`, and `ms`. |
| `approval` | INFO | A refund approval decision is recorded. Include `tool`, `decision`, and `reason`. |
| `guardrail_blocked` | WARNING | Feature 3 blocks input. Include `rule` (`empty`, `too_long`, or `jailbreak`) and masked `text`. |
| `prompt_leak_blocked` | WARNING | Feature 3 replaces a leaking reply. |
| `chat_flagged` | WARNING | Feature 3 flags a thread after its third block. Include `ticket_id`. |
| `error` | ERROR | An operation breaks. Include `where` and masked `error`. |

## 4. Acceptance criteria

- **R24-a:** Given the QuickBasket sample data, when the customer asks “Where is order QB-1005?”, then the agent calls `get_order` with `order_id` set to `QB-1005` and reports that it is out for delivery. The available tool names match the five in R24.
- **R25-a:** Given an agent with the QuickBasket policies loaded, when it handles “کیا آرڈر QB-1005 پہنچ گیا؟” or “QB-1005 kahan tak pohancha?”, then it looks up the order and replies in Urdu script or Roman Urdu respectively. An English query gets an English reply.
- **R25-b:** Given a refund request, when the agent prepares its reply, then it checks eligibility before promising any refund. Given an unresolved QuickBasket complaint, when the agent has the details required to escalate, then it creates a ticket. Given an unrelated question, when it replies, then it redirects to QuickBasket support.
- **R26-a:** Given a lookup of `QB-1005` in thread `case-1`, when the customer asks “What about its delivery fee?” in that thread, then the agent uses the prior order reference. After `new`, the same follow-up requires an order reference because the new thread has no chat history.
- **R27-a:** Given a terminal chat and an order lookup, when the agent works on the reply, then staff see the tool name before the final checked reply appears. When staff type `exit`, then the session ends.
- **R28-a:** Given that `get_order` raises an exception for `QB-1005`, when the customer asks for its status, then the agent apologizes, offers a ticket, writes a failed `tool_call` and an `error` record, and can answer the next turn.
- **R29-a:** Given a scripted fake model and no API key, when the agent handles an order question, then it uses that supplied model. Given a configured `MODEL`, when staff start the real CLI chat, then model selection follows that setting.
- **L1/L2-a:** Given a missing log directory and thread `case-1`, when the agent handles one successful order lookup, then the log contains independently parseable JSON objects, one per line, with ISO times, levels, event names, and the same thread ID.
- **L3-a:** Given one example of each event in L3, when written, then each uses the level and fields in the table. Given an input or output block, when the replacement reply is displayed, then the associated warning and the replacement `message_out` are both recorded.
- **L4-a:** Given event details containing `0300-1234567`, `12345-1234567-1`, `demo@example.com`, and `4111 1111 1111 1111` nested in tool arguments and error details, when the events are written, then the four replacement labels appear and the raw values and configured API key are absent. Given a 600-character message after masking, then its logged text is 500 characters at most. A blocked-input excerpt is 200 characters at most.
- **L5-a:** Given a successful `get_order` call with `QB-1005`, when it completes, then the log records the tool name, `args.order_id`, `ok: true`, and a nonnegative duration in milliseconds.
- **L6-a:** Given staff reject a pending `issue_refund` with “Duplicate request”, when the decision is recorded, then an INFO `approval` record contains the tool name, `reject`, and that reason.
- **L7-a:** Given one message in, one message out, two tool calls with one failure, one block of each kind, two `issue_refund` decisions of `approve` and `auto`, one rejection, and one ERROR record, when summarized, then the eight counts in L7 order are 1, 1, 2, 1, 2, 2, 1, and 1.
- **L8-a:** Given 25 log entries, when staff run `logs`, then the terminal prints the counts for the full file. When they run `logs --last 20`, then it displays entries 6 through 25 in readable form.

## 5. Edge cases

- Unknown order such as `QB-9999` in the sample data. Report that the order could not be found and ask staff to verify the ID. A lookup miss is an expected tool result.
- Empty or whitespace-only customer message. Feature 3 blocks it with rule `empty`, logs the block, and returns the standard safety reply.
- A tool throws an exception. Show the R28 apology and ticket offer. Keep masked diagnostic details in the log.
- Missing or empty log file. Show zero summary counts and no recent entries.

## 6. Not included

- Feature 3 guardrail and approval middleware implementation, attack testing, and evaluation runs.
- Bonus ticket triage, real payments, SMS, WhatsApp, or document retrieval.
- Chat history across process restarts or durable ticket and refund storage.

## 7. Questions and client answers

| Question | Client's answer |
| --- | --- |
| What starts a fresh chat? | Staff enter `new` in the terminal (R27). |
| Which refund operation requires staff approval? | `issue_refund` requires approval before it runs (R24, G8). |

## 8. Change log

- v1 (2026-12-18) — First specification for R24–R29 and L1–L8.

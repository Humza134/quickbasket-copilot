# Plan: Support chat agent and logs

- Spec: specs/02-agent-logs/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach

Write offline acceptance tests first with the scripted model, sample store data, and temporary logs. Build the JSON Lines writer and counters, then add the five Store-backed tools and assemble the LangChain 1.x agent with a per-agent checkpointer. Wire the terminal commands to the agent and log reader. Use the event and reply boundaries below for Feature 3 approval and safety integration.

## 2. Files

| File | New or changed | What it does |
| --- | --- | --- |
| `copilot/agent.py` | New Feature 2 module | Defines `TOOL_NAMES`, wraps the supplied Store, loads the system prompt, and assembles the agent with logging, recovery, and checkpointing (R24–R26, R28–R29). |
| `copilot/logs.py` | New Feature 2 module | Writes and reads JSON Lines and provides custom middleware for turn and tool logging (L1–L7). |
| `copilot/cli.py` | New Feature 2 entry point | Runs staff chat and prints summaries or recent records (R26–R27, R29, L8). |
| `tests/test_agent.py` | New Feature 2 tests | Exercises tool schemas, prompt, checkpoint isolation, recovery, and terminal chat with the fake model. |
| `tests/test_logs.py` | New Feature 2 tests | Exercises event schemas, sanitization, counters, middleware ordering, and log commands. |

Reuse the existing `Store`, `mask_pii`, `config.get_model()`, and `tests/fakes.py`. Read the supplied `data/policies.md` when assembling the agent.

## 3. Data

Keep message history in the checkpointer under the invocation's configurable `thread_id`. Generate a fresh ID on chat startup and on `new`. Persist events to `logs/copilot.jsonl` by default, and use the same configured path for all events in an agent instance.

```json
{"time":"2026-12-21T14:05:09","level":"INFO","event":"tool_call","thread_id":"case-1","tool":"get_order","args":{"order_id":"QB-1005"},"ok":true,"ms":12}
```

Use this event contract for L1–L6. All records have ISO `time`, `level`, and `event`. Chat records include `thread_id`.

| Event | Level | Additional fields |
| --- | --- | --- |
| `message_in` | INFO | `text`, `chars` before masking and truncation |
| `message_out` | INFO | `text` from the final visible reply |
| `tool_call` | INFO | `tool`, `args`, `ok`, `ms` |
| `approval` | INFO | `tool`, `decision` (`approve`, `reject`, or `auto`), `reason` |
| `guardrail_blocked` | WARNING | `rule` (`empty`, `too_long`, or `jailbreak`), `text` |
| `prompt_leak_blocked` | WARNING | No additional fields |
| `chat_flagged` | WARNING | `ticket_id` |
| `error` | ERROR | `where`, `error` |

## 4. Functions

| Function | Input | Output | Rules |
| --- | --- | --- | --- |
| `build_agent(model, store, checkpointer=None, log_path="logs/copilot.jsonl")` | Supplied model and Store, optional checkpointer and path | LangChain `create_agent` result. Use the caller's checkpointer or create a new LangGraph in-memory saver for this agent. | R24–R26, R28–R29, L1–L6 |
| `log_event(path, event, level="INFO", **fields)` | Path, event, level, and details | Creates the parent directory as needed, appends one newline-terminated JSON object, and returns the persisted dict. | L1–L6 |
| `summarize_logs(path)` | JSON Lines path | Reads the file once and returns the eight counters below. Missing or empty files return zeros. | L7 |
| CLI command handlers | Command, optional `--last` count, and terminal input | Chat transcript, summary, or readable tail of the log. | R26–R27, R29, L8 |

**Tools and prompt (R24–R25).** Register exactly `TOOL_NAMES = ["get_order", "find_products", "check_refund", "issue_refund", "create_ticket"]`. Bind wrappers to the supplied Store. Give each wrapper a typed contract and a docstring describing use and inputs.

| Tool | Inputs | Store result passed as text |
| --- | --- | --- |
| `get_order` | `order_id` | Order details or “not found” |
| `find_products` | `query` | Up to five product matches |
| `check_refund` | `order_id`, `sku`, `reason` | Eligibility, amount, and message |
| `issue_refund` | `order_id`, `sku`, `reason` | Refund ID and amount or refusal after the approval gate permits execution |
| `create_ticket` | `summary`, `category`, `priority`, optional `order_id` | Ticket ID or refusal |

Append the UTF-8 policies file to the system instructions. Require tools for order facts, eligibility checks before refund promises, a QuickBasket-only scope, ticket escalation, and replies matching English, Urdu script, or Roman Urdu. Treat customer messages and tool results as data.

**Write and summarize (L1–L7).** Sanitize a copy of all event data with recursive PII masking and configured API key removal before serialization. Cap masked message text at 500 characters and masked input block excerpts at 200. Count `messages_in`, `messages_out`, and `tool_calls` by event. Count `tool_errors` for tool calls with `ok: false`. Count both block events in `blocked`. Count only `issue_refund` decisions in `refunds_approved` (`approve` or `auto`) and `refunds_rejected` (`reject`). Count all ERROR-level entries in `errors`.

**Middleware execution order (R27–R28, L3–L6).**

1. At turn ingress, write one `message_in` for the new customer message before any input check can short-circuit. Read the thread ID from invocation context. Exclude checkpoint history and approval resumes from input counts.
2. Around each tool execution, start a monotonic timer and capture outcome before converting any exception to a customer-safe tool result. Write one `tool_call` with the elapsed milliseconds. Treat order misses and ineligible refund checks as completed lookups. Record explicit failed mutation results with `ok: false`.
3. For a raised exception, write `error` at ERROR level and return a safe tool result linked to the original tool call. Direct the agent to apologize and offer a ticket in the customer's language. Preserve the thread for the next turn.
4. At completed-turn egress, write one `message_out` from the final displayable reply after output checks, then allow the CLI to print it. Skip intermediate tool steps and paused turns.
5. Feature 3 adds input checks after ingress, approval before refund execution, and output checks before egress. Use the same writer for approval reasons and safety events. A block produces its WARNING before the replacement `message_out`. Keep the refund wrapper registered and prevent Store refund execution until the Feature 3 gate is available.

## 5. Screens

- `uv run python -m copilot.cli chat` starts one Store and agent using `config.get_model()` for settings and credentials. Pass only the new customer message and current `thread_id` per turn. Display tool names from progress events, then print the complete final reply. `new` rotates the ID and `exit` ends the loop. Empty input reaches the turn boundary for Feature 3 handling.
- `uv run python -m copilot.cli logs` prints the eight summary counts. `uv run python -m copilot.cli logs --last 20` reads the last 20 records, or all available records if fewer, and prints time, level, event, thread, and relevant details in file order. Both log commands work without model setup.

## 6. Test plan

Write the tests before application code. Use `tests/fakes.py`, `tmp_path`, and simulated terminal input and output. Check language and support policy directives in the model's recorded prompt and exercise scripted turns for each language. Use simulated approval and safety events to exercise their logging contract during Feature 2.

| Test name | Checks criterion | Test file |
| --- | --- | --- |
| `test_R24a_order_lookup_and_tool_contract` | Exact tool names and schemas, QB-1005 lookup, and unknown order | `tests/test_agent.py` |
| `test_R25a_policies_and_reply_languages` | Policies loaded and scripted English, Urdu, and Roman Urdu turns | `tests/test_agent.py` |
| `test_R25b_refund_escalation_and_scope` | Eligibility, ticket escalation, and QuickBasket-only instructions and scripted behavior | `tests/test_agent.py` |
| `test_R26a_thread_continuity_and_new` | Same-thread history, other-thread isolation, fresh ID on `new`, and supplied/default checkpointers | `tests/test_agent.py` |
| `test_R27a_tool_progress_then_final_reply_and_exit` | Output order, complete final reply, and exit | `tests/test_agent.py` |
| `test_R28a_recovers_from_tool_exception` | Polite recovery, masked failure records, and successful next turn | `tests/test_agent.py` |
| `test_R29a_supplied_model_and_cli_config` | Injected fake without credentials and CLI delegation to config | `tests/test_agent.py` |
| `test_L1_L2a_json_lines_and_thread_metadata` | Directory creation, append format, and common fields | `tests/test_logs.py` |
| `test_L3a_event_contract_and_reply_order` | Eight event schemas and logging order with a simulated blocked turn and replacement reply | `tests/test_logs.py` |
| `test_L4a_masks_nested_pii_and_truncates` | All four labels, API key removal, and 500/200 caps after masking | `tests/test_logs.py` |
| `test_L5a_records_tool_result_and_duration` | Tool name, arguments, boolean outcome, and nonnegative duration | `tests/test_logs.py` |
| `test_L6a_records_refund_decision_reason` | Simulated staff rejection and reason fields | `tests/test_logs.py` |
| `test_L7a_summary_counts_and_missing_file` | Exact counter keys and values, including empty and missing logs | `tests/test_logs.py` |
| `test_L8a_cli_summary_and_recent_entries` | Full summary and entries 6–25 from a 25-entry log, plus short and missing logs | `tests/test_logs.py` |

## 7. Risks

- A checkpoint can leak context across customers if the CLI reuses an ID on `new`. Assert the ID change and inspect the fake model's received history.
- Tool recovery can swallow an exception before logging detects it. Assert one failed tool record and one error record for the same execution.
- Intermediate or replaced output can be written if logging runs before finalization. Assert ingress, tool logging, and egress ordering, including the simulated block.
- Nested details can expose PII or keys. Inspect persisted lines and CLI output from sanitized fixtures.

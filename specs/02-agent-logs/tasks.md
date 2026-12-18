# Tasks: Support chat agent and logs

- Plan: specs/02-agent-logs/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [ ] 1 (R24–R29, L1–L8): Write the unit tests first in `tests/test_agent.py` and `tests/test_logs.py`. Follow the test plan with at least eight tests total and coverage for each acceptance criterion. Use the fake model, temporary paths, and simulated CLI input, approval decisions, and safety events. Run the two test files and confirm the new tests fail for the expected missing Feature 2 behavior before starting implementation.
- [ ] 2 (L1–L4, L6): Implement `log_event` in `copilot/logs.py`. Done when all eight event shapes can be appended with correct metadata, nested masking, key removal, and text limits.
- [ ] 3 (L7): Implement `summarize_logs` in `copilot/logs.py`. Done when the eight counters match the mixed-event fixture and return zeros for empty and missing files.
- [ ] 4 (R24): Define `TOOL_NAMES` and wrap the five Store methods in `copilot/agent.py` with exact schemas and docstrings. Done when successful results and expected misses reach the model as text and refund execution remains gated.
- [ ] 5 (R25–R26, R29): Assemble `build_agent` in `copilot/agent.py` using the policy prompt, supplied model, and supplied or default in-memory checkpointer. Done when the prompt, injected-model, and isolated-thread tests pass.
- [ ] 6 (L1–L5): Implement custom logging middleware in `copilot/logs.py` and wire it in `copilot/agent.py`. Done when chat events share the thread ID, tool executions have measured outcomes, and the middleware logs only the final displayable reply after finalization.
- [ ] 7 (R28, L3–L5): Implement tool exception recovery in `copilot/agent.py` and pass outcomes to the logging middleware. Done when an exception produces one failed tool record, one masked error record, a polite ticket offer, and a working next turn.
- [ ] 8 (R26–R27, R29): Implement `chat` in `copilot/cli.py`. Done when staff see tool progress before the final reply, `new` rotates the thread ID, and `exit` ends the loop.
- [ ] 9 (L7–L8): Implement `logs` and `logs --last 20` in `copilot/cli.py`. Done when staff can read the full summary and readable recent records without a model or credential.
- [ ] Last: Run `uv run pytest`, review the acceptance criteria and technical contract, and set the spec status to Done once merged. Done when all tests are green offline without an API key and the feature is merged.

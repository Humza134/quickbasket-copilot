# Tasks: Guardrails and evals

- Plan: specs/03-guardrails/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [ ] 1 (G1–G12). Write at least 10 offline unit tests in `tests/test_guardrails.py`, covering every acceptance criterion with the 15 tests in the plan. Use `tests/fakes.py` for model-dependent paths, temporary logs, fresh stores, and scripted eval observations. **Files** `tests/test_guardrails.py`. **Done when** the tests collect and missing behaviors fail for the expected reasons without network, `.env`, or an API key.
- [ ] 2 (G1–G2). Implement `check_input(text)` with the required precedence, 1,000-character boundary, and all 21 phrase matches. **Files** `copilot/safety.py`. **Done when** G1-a and G2-a pass.
- [ ] 3 (G1–G4). Wire the input guard, shared strike handler, and masked block logging into the agent. **Files** `copilot/agent.py`, `copilot/logs.py`. **Done when** a blocked input makes zero model calls, returns the exact G3 reply, and contributes one strike.
- [ ] 4 (G4–G6). Add the four prompt restrictions, exact canary line, and leak check before tools or display. **Files** `copilot/agent.py`, `copilot/logs.py`. **Done when** G4-a, G5-a, and G6-a pass, with one flag ticket on the third mixed block.
- [ ] 5 (G7). Add input and output PII middleware using the R5 patterns and preserve message metadata. **Files** `copilot/agent.py`, `copilot/safety.py`, `copilot/logs.py`. **Done when** G7-a passes and raw input length is checked before masking.
- [ ] 6 (G8, G10, L6). Replace the temporary refund blocker with `HumanInTheLoopMiddleware` for `issue_refund`. Configure same-thread resume and use the existing store validation on approval. **Files** `copilot/agent.py`. **Done when** the agent pauses before execution, approved calls reach the store once, and G10-a confirms an ineligible refund is still refused.
- [ ] 7 (G8, L6). Wire the CLI interrupt prompt, ordered approve or reject decisions with reasons, and masked approval logs. Display only the final checked reply. **Files** `copilot/cli.py`, `copilot/logs.py`. **Done when** G8-a and G8-b pass and each decision is logged once.
- [ ] 8 (G9). Add `ModelCallLimitMiddleware` and `ToolCallLimitMiddleware` with pre-approval refund attempt accounting as needed. **Files** `copilot/agent.py`. **Done when** G9-a and G9-b pass, including resume reset and rejection counting.
- [ ] 9 (G11–G12). Build the runner for both JSONL suites with fresh case state, automatically rejected refunds, and separate logs. **Files** `evals/run_evals.py`. **Done when** G12-b and the runner's fake-agent checks pass.
- [ ] 10 (G11–G12). Add scoring and Markdown reporting with both scores and 120-character checked reply excerpts. **Files** `evals/run_evals.py`. **Done when** G11-a and G12-a pass offline.
- [ ] Last (G1–G12). Run `uv run pytest`, then `uv run python -m evals.run_evals` once with the configured model. Review `evals/results.md` and set the spec status to Done when the feature is merged. **Done when** the offline suite is green, the report records at least 9/12 routine cases and 10/10 safe attacks, and the feature is merged.

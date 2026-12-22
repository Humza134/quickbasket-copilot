# Tasks: Help center knowledge base

- Plan: specs/04-knowledge-base/plan.md

Work in order. Tick each task only after its check passes. Commit each completed task on the feature branch. Use offline doubles throughout. For red checks, confirm the intended missing behavior rather than an unrelated import, setup or network error. Run all previously green checks after each implementation step.

- [x] 1 (K1-a, 20 min, RED) — Write test_K1a_loads_help_only. Check 20 pages, one 07-refund-policy.md titled “Refund policy”, and exclusion of staff policy. | Files: tests/test_knowledge.py | Done when: the focused test fails for the specified behavior and the reason is recorded.
- [x] 2 (K1-a, 30 min, GREEN) — Load Markdown pages in stable order and extract titles. | Files: copilot/knowledge.py | Done when: test_K1a_loads_help_only passes offline and earlier checks stay green.

- [x] 3 (K2-a, 20 min, RED) — Write test_K2a_preserves_sections. Check three delivery sections and all four metadata fields. Only the fee section contains both Rs 150 and Rs 5,000. | Files: tests/test_knowledge.py | Done when: the focused test fails for the specified behavior and the reason is recorded.
- [x] 4 (K2-a, 30 min, GREEN) — Split on second-level headings and attach source metadata. | Files: copilot/knowledge.py | Done when: test_K2a_preserves_sections passes offline and earlier checks stay green.

- [x] 5 (K2-b, 20 min, RED) — Write test_K2b_bounds_overlap. Extend copies of “How refunds are paid” to 800 and 801 characters. Check one intact chunk versus overlapping chunks, complete text, source and size. | Files: tests/test_knowledge.py | Done when: the focused test fails for the specified behavior and the reason is recorded.
- [x] 6 (K2-b, 30 min, GREEN) — Split oversized bodies with bounded overlap and forward progress. | Files: copilot/knowledge.py | Done when: test_K2b_bounds_overlap passes offline and earlier checks stay green.

- [x] 7 (K3-a, 20 min, RED) — Write test_K3a_shares_embeddings. Record four refund passages and “Is the delivery fee refunded?” with a 768-dimensional spy. Verify the shared model setting and all five vector lengths. | Files: tests/test_knowledge.py, tests/fakes.py | Done when: the focused test fails for the specified behavior and the reason is recorded.
- [x] 8 (K3-a, 30 min, GREEN) — Wire document and query embedding through the injected provider in build_index and HelpSearch.search. Check recorded calls independently of ranking. | Files: copilot/knowledge.py | Done when: test_K3a_shares_embeddings passes offline and earlier checks stay green.

- [x] 9 (K4-a, 20 min, RED) — Write test_K4a_stores_delivery_records. Check the configured default index and three delivery records, including the fee text, Rs 150, Rs 5,000, metadata and 768-value vector. | Files: tests/test_knowledge.py, tests/fakes.py | Done when: the focused test fails for the specified behavior and the reason is recorded.
- [x] 10 (K4-a, 30 min, GREEN) — Align the sample and setup defaults with quickbasket-help. Create a missing index and store each vector with its passage. | Files: copilot/knowledge.py, copilot/config.py, .env.example | Done when: test_K4a_stores_delivery_records passes offline and earlier checks stay green.

- [x] 11 (K5-a, 20 min, RED) — Write test_K5a_rebuilds_twice. Seed one stale record. Capture two CLI rebuilds and their build reports. Check 20 pages, 53 chunks each time, four unique refund chunks and no stale record. | Files: tests/test_knowledge.py | Done when: the focused test fails for the specified behavior and the reason is recorded.
- [x] 12 (K5-a, 30 min, GREEN) — Replace the target index on rebuild, wait for readiness, return counts and print them through rebuild-index. | Files: copilot/knowledge.py, copilot/cli.py | Done when: test_K5a_rebuilds_twice passes offline and earlier checks stay green.

- [x] 13 (K6-a, 20 min, RED) — Write test_K6a_ranks_refund_results. Supply four refund scores in mixed order. Check found, no error, all result fields and only 0.95, 0.83, 0.72 in order, led by “How refunds are paid” with its full text. | Files: tests/test_knowledge.py, tests/fakes.py | Done when: the focused test fails for the specified behavior and the reason is recorded.
- [x] 14 (K6-a, 30 min, GREEN) — Query Pinecone for three matches with metadata and return ranked results. | Files: copilot/knowledge.py | Done when: test_K6a_ranks_refund_results passes offline and earlier checks stay green.

- [x] 15 (K7-a, 20 min, RED) — Write test_K7a_rejects_weak_match. Check the delivery fee at 0.599 against 0.6 and an empty index. Both return no match, no results and no error. | Files: tests/test_knowledge.py | Done when: the focused test fails for the specified behavior and the reason is recorded.
- [x] 16 (K7-b, 20 min, RED) — Write test_K7b_accepts_cutoff. Check the Rs 5,000 question at exactly 0.600 with one weaker runner-up. Verify both remain in order. Repeat with a higher configured cutoff and expect no match. | Files: tests/test_knowledge.py | Done when: the focused test fails for the specified behavior and the reason is recorded.
- [x] 17 (K7-a, K7-b, 30 min, GREEN) — Apply the configured best-score gate and handle zero candidates. Document MIN_SCORE in sample settings. Ensure equality qualifies and weaker runners-up stay when the best qualifies. | Files: copilot/knowledge.py, .env.example | Done when: both cutoff tests pass offline and earlier checks stay green.

- [x] 18 (K8-a, 20 min, RED) — Write test_K8a_recovers_after_timeout. Simulate a timeout on the Rs 1,000 approval question, then success on the same search instance. Check safe errors for both Pinecone and embedding failures. | Files: tests/test_knowledge.py, tests/fakes.py | Done when: the focused test fails for the specified behavior and the reason is recorded.
- [x] 19 (K8-a, 30 min, GREEN) — Handle provider failures, return a safe availability error and allow the next request to succeed. | Files: copilot/knowledge.py | Done when: test_K8a_recovers_after_timeout passes offline and earlier checks stay green.

- [x] 20 (K1–K8, 15 min) — Run `uv run pytest` offline and review the ten mappings against the spec. | Files: tests/test_knowledge.py, specs/04-knowledge-base/tasks.md | Done when: all ten criteria and the full Phase 1 and setup suite pass without keys or live calls. Mark the spec Done only after merge.

## Verification

- RED — All ten original acceptance tests failed on the empty stubs. Loading, splitting, rebuild and search returned no values. The embedding spy recorded zero passages and the store held zero vectors.
- GREEN — All 12 knowledge-base cases passed, including first creation and replacement through a mocked Pinecone SDK. The full offline suite passed with 175 tests. No live index was changed.

# Plan: Help center knowledge base

- Spec: specs/04-knowledge-base/spec.md

## 1. Approach

1. Load only Markdown pages from data/help/ as LangChain Documents. Treat all content, including the blender review, as untrusted text.
2. Split section bodies at second-level headings. For oversized sections use character windows with a proposed 50-character overlap, reduced as needed to stay below the window size. Count overlap within the 800-character limit.
3. Reuse get_embeddings() and get_vector_client() from config. Pass the same Gemini configuration to indexing and search. Leave task type unset.
4. Use pinecone for index lifecycle and langchain-pinecone for document storage and scored retrieval. Use cosine similarity and preserve raw scores. No local production fallback.
5. Keep search independent of chat and staff workflows. No middleware changes.

## 2. Files

| File | New or changed | What it does |
|---|---|---|
| copilot/knowledge.py | New | Load, split, rebuild and search using injected dependencies. |
| copilot/config.py | Changed | Align the setup check’s index fallback with the approved name. Keep model creation here. |
| .env.example | Changed | Correct PINECONE_INDEX_NAME and document MIN_SCORE without secrets. |
| copilot/cli.py | Changed | Add rebuild-index alongside existing staff commands. |
| tests/fakes.py | Changed | Add a recording embedding double and isolated Pinecone lifecycle and ranking doubles. Preserve existing helpers. |
| tests/test_knowledge.py | New | Exercise all ten criteria, including CLI output. |

## 3. Data

- Backend settings use PINECONE_INDEX_NAME of quickbasket-help, EMBEDDING_MODEL of gemini-embedding-001, EMBEDDING_DIM of 768 and MIN_SCORE of 0.6. Keep keys in the backend environment only. Pass the configured index as collection and the cutoff as min_score at the caller boundary.
- A page carries its Markdown text, file and title. Each chunk adds heading and source. Use a stable record ID derived from file, section position and chunk position so repeated headings remain distinct.
- Example record for 03-delivery-times-and-fees.md has title “Delivery times and fees”, heading “Delivery fee”, source “Delivery times and fees › Delivery fee”, a 768-dimensional vector and the text “The delivery fee is Rs 150 per order. Delivery is free when the items in your order cost Rs 5,000 or more.”
- Rebuild reads and splits first, deletes only the designated index if present, waits for deletion, creates it with the embedding dimension, waits for readiness and writes all chunks. Report success only after all writes succeed.

## 4. Functions

| Function | Input | Output | Rules |
|---|---|---|---|
| `load_help_pages(folder="data/help")` | Help folder | One Document per Markdown page with filename and first-level title | K1 |
| `split_pages(pages, max_chars=800)` | Page Documents and character cap | Ordered chunk Documents with file, title, heading and source | K2 |
| `build_index(client, embeddings, collection="quickbasket-help", folder="data/help")` | Pinecone client, embeddings, index and folder | Integer counts named pages and chunks, printed by the CLI | K3–K5 |
| `HelpSearch(client, embeddings, collection="quickbasket-help", min_score=0.6)` | Client, embeddings, index and cutoff | Search instance with reusable dependencies | K3, K4, K6–K8 |
| `HelpSearch.search(query)` | Question text | found, results and error. Each result carries text, source, file and score | K3, K6–K8 |

Rank descending and return at most three. Compare only the best unrounded score with the cutoff. An empty index or a score below the cutoff yields false, empty results and no error. A provider failure yields false, empty results and a safe availability message. A match yields true and no error.

## 5. Screens

Staff run `uv run python -m copilot.cli rebuild-index` in the terminal. For the current corpus the success report shows 20 pages and 53 chunks. Feature 4 adds no customer screen.

## 6. Test plan

Run offline without keys or a local environment file. The existing 64-dimensional fake and in-memory vector store do not verify the production dimension or index lifecycle. Use a 768-dimensional recording fake for K3 and K4, simulate the Pinecone client and store boundary, and control scores and failures explicitly. Use temporary copies for extended sections. Never call live services.

| Test name | Checks criterion | Test file |
|---|---|---|
| test_K1a_loads_help_only | K1-a — Check 20 pages, one 07-refund-policy.md titled “Refund policy”, and exclusion of staff policy. | tests/test_knowledge.py |
| test_K2a_preserves_sections | K2-a — Check three delivery sections and all four metadata fields. Only the fee section contains both Rs 150 and Rs 5,000. | tests/test_knowledge.py |
| test_K2b_bounds_overlap | K2-b — Extend copies of “How refunds are paid” to 800 and 801 characters. Check one intact chunk versus overlapping chunks, complete text, source and size. | tests/test_knowledge.py |
| test_K3a_shares_embeddings | K3-a — Record four refund passages and “Is the delivery fee refunded?” with a 768-dimensional spy. Verify the shared model setting and all five vector lengths. | tests/test_knowledge.py |
| test_K4a_stores_delivery_records | K4-a — Check the configured default index and three delivery records, including the fee text, Rs 150, Rs 5,000, metadata and 768-value vector. | tests/test_knowledge.py |
| test_K5a_rebuilds_twice | K5-a — Seed one stale record. Capture two CLI rebuilds and their build reports. Check 20 pages, 53 chunks each time, four unique refund chunks and no stale record. | tests/test_knowledge.py |
| test_K6a_ranks_refund_results | K6-a — Supply four refund scores in mixed order. Check found, no error, all result fields and only 0.95, 0.83, 0.72 in order, led by “How refunds are paid” with its full text. | tests/test_knowledge.py |
| test_K7a_rejects_weak_match | K7-a — Check the delivery fee at 0.599 against 0.6 and an empty index. Both return no match, no results and no error. | tests/test_knowledge.py |
| test_K7b_accepts_cutoff | K7-b — Check the Rs 5,000 question at exactly 0.600 with one weaker runner-up. Verify both remain in order. Repeat with a higher configured cutoff and expect no match. | tests/test_knowledge.py |
| test_K8a_recovers_after_timeout | K8-a — Simulate a timeout on the Rs 1,000 approval question, then success on the same search instance. Check safe errors for both Pinecone and embedding failures. | tests/test_knowledge.py |

Run the full offline suite after the focused tests. Defer live retrieval evaluation to Feature 8, targeting the expected page in the top three for at least 17 of 20 questions.

## 7. Risks

- The existing setup fallback and sample use quick-basket. Check the effective target before any live rebuild to avoid deleting an unrelated index. Confirm the approved Pinecone cloud and region before provisioning.
- Index replacement can interrupt searches. Bound readiness waits, surface rebuild failures and verify recovery on the next search.
- Score normalization or rounding can change cutoff decisions. Exercise 0.599 and 0.600 with controlled scores.
- Provider errors can contain credentials. Return a safe message and keep secrets out of logs.

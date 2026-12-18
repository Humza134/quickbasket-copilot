# Plan: Store tools and privacy

- Spec: specs/01-store-tools/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach

- Write unit tests from the acceptance criteria and confirm they fail before implementing the feature.
- Build the text masker, then load the starter data and implement normalized order lookup and catalog search.
- Use the same eligibility checks for refund inquiries and issuance. Recheck against current store state before assigning an ID or recording a refund.
- Keep tickets, refunds, and their sequences local to each store instance. This feature uses plain Python and runs offline.

## 2. Files

| File | New or changed | What it does |
|---|---|---|
| `tests/test_store.py` | New | Unit tests for every acceptance criterion. |
| `copilot/safety.py` | New | Replaces supported PII with the labels in R5. |
| `copilot/store.py` | New | Loads orders and products and provides order, product, refund, and ticket operations. |
| `copilot/config.py` | Existing dependency | Supplies `store_today()` when a store date is omitted. |
| `data/orders.json`, `data/products.json` | Existing inputs | Supply the starter records and test cases. |

## 3. Data

- Load orders and products from `data_dir`. Match each order-line SKU to its catalog entry for the name and category. Use the order-line quantity and price for historical totals and refunds.
- For QB-1001, the F-102 order line has quantity 2 and price 260. Its line total is 520. Use the catalog entry for the product name and category.
- A refund record contains `refund_id`, `order_id`, `sku`, `reason`, and `amount`. An example is RF-0001 for QB-1001, F-102, damaged, amount 520.
- A ticket record contains `ticket_id`, `summary`, `category`, `priority`, and `order_id`. An example is T-0001 for “Check delivery,” category `delivery_problem`, priority `normal`, and order QB-1001.

## 4. Functions

| Function | Input | Output | Rules |
|---|---|---|---|
| `copilot.safety.mask_pii(text)` | Text | Text with supported PII replaced by its labels | R4, R5 |
| `copilot.store.normalize_order_id(text)` | Text | Canonical order ID or `None` | R1 |
| `copilot.store.Store(data_dir="data", today=None)` | Data directory and optional date text | Store with independent, initially empty ticket and refund lists | R18 |
| `Store.get_order(order_id)` | Order ID | Contract order fields, masked phone and note, line totals, delivery fee and total, or `None` | R1–R4 |
| `Store.find_products(query)` | Search text | Up to five results with `sku`, `name`, `category`, `price`, and `in_stock` | R6 |
| `Store.check_refund(order_id, sku, reason)` | Order ID, SKU, and reason | `eligible`, `amount`, and `message`; refusal amount is zero | R7–R14 |
| `Store.issue_refund(order_id, sku, reason)` | Order ID, SKU, and reason | `ok` with `refund_id` and `amount` on success, or `ok` with `error` on refusal | R7–R14 |
| `Store.create_ticket(summary, category, priority, order_id=None)` | Summary, category, priority, and optional order ID | `ok` with `ticket_id` on success, or `ok` with `error` on refusal | R15–R18 |
| `Store.list_tickets()` | No arguments | This store's ticket records with the fields in section 3 | R15–R18 |
| `Store.list_refunds()` | No arguments | This store's refund records with the fields in section 3 | R13, R14, R18 |

## 5. Screens

This feature has no screens. The store methods return the data specified by the technical contract.

## 6. Test plan

Write 29 named tests, one for each criterion. Parameterize input variants and the reason/category matrix where appropriate. Use the starter data, explicit test dates, and a fresh store per independent case. Run without network access, credentials, or a real model.

| Test name | Checks criterion | Test file | Contract functions exercised |
|---|---|---|---|
| `test_R1a_normalizes_supported_order_ids` | R1-a. Canonical ID for supported spellings and surrounding whitespace | `tests/test_store.py` | `normalize_order_id`, `Store.get_order` |
| `test_R1b_rejects_malformed_order_ids` | R1-b. Wrong digit count and embedded IDs | `tests/test_store.py` | `normalize_order_id` |
| `test_R2a_returns_full_order_and_totals` | R2-a. QB-1001 response fields and totals | `tests/test_store.py` | `Store.get_order` |
| `test_R2b_missing_order_returns_none` | R2-b. Absent QB-9999 | `tests/test_store.py` | `Store.get_order` |
| `test_R3a_masks_order_phone` | R3-a. Masked order phone with no full number in response | `tests/test_store.py` | `Store.get_order` |
| `test_R4a_masks_note_phone` | R4-a. QB-1018 note retains surrounding text | `tests/test_store.py` | `Store.get_order`, `mask_pii` |
| `test_R4b_masks_note_email` | R4-b. QB-1025 note retains surrounding text | `tests/test_store.py` | `Store.get_order`, `mask_pii` |
| `test_R5a_masks_all_pii_labels` | R5-a. Four labels and exact preservation of unrelated text | `tests/test_store.py` | `mask_pii` |
| `test_R5b_masks_phone_and_card_variants` | R5-b. Contiguous and separated mobile and card formats | `tests/test_store.py` | `mask_pii` |
| `test_R6a_searches_name_and_sku` | R6-a. Case-insensitive matching and out-of-stock result fields | `tests/test_store.py` | `Store.find_products` |
| `test_R6b_caps_results_and_handles_blank_search` | R6-b. Five-result cap and empty or whitespace-only input | `tests/test_store.py` | `Store.find_products` |
| `test_R7a_refuses_undelivered_order` | R7-a. Refusal at both entry points and no record | `tests/test_store.py` | `Store.check_refund`, `Store.issue_refund`, `Store.list_refunds` |
| `test_R8a_matches_sku_on_order_case_insensitively` | R8-a. Case-insensitive line match and SKU absent from order | `tests/test_store.py` | `Store.check_refund` |
| `test_R9a_normalizes_supported_refund_reasons` | R9-a. Allowed spellings and an unsupported reason | `tests/test_store.py` | `Store.check_refund` |
| `test_R10a_enforces_reason_category_matrix` | R10-a. All six reasons for each of the four categories | `tests/test_store.py` | `Store.check_refund` |
| `test_R11a_general_days_6_and_7_are_eligible` | R11-a. General-item dates below and at the limit | `tests/test_store.py` | `Store.check_refund` |
| `test_R11b_general_day_8_is_too_late` | R11-b. General-item refusal with zero amount | `tests/test_store.py` | `Store.check_refund` |
| `test_R11c_fresh_day_0_is_eligible` | R11-c. Fresh refund on delivery day | `tests/test_store.py` | `Store.check_refund` |
| `test_R11d_fresh_day_1_is_eligible` | R11-d. Fresh-item refund at the limit | `tests/test_store.py` | `Store.check_refund` |
| `test_R11e_fresh_day_2_is_too_late` | R11-e. Fresh-item refusal with zero amount | `tests/test_store.py` | `Store.check_refund` |
| `test_R12a_refunds_line_amount_only` | R12-a. Quantity × order-line price excludes delivery and other lines | `tests/test_store.py` | `Store.check_refund`, `Store.issue_refund` |
| `test_R13a_refuses_duplicate_order_line` | R13-a. Duplicate refusal and original record preserved | `tests/test_store.py` | `Store.check_refund`, `Store.issue_refund`, `Store.list_refunds` |
| `test_R14a_refusal_between_successes_preserves_sequence` | R14-a. Revalidation and sequential refund IDs across a refusal | `tests/test_store.py` | `Store.issue_refund`, `Store.list_refunds` |
| `test_R14b_missing_order_does_not_consume_refund_id` | R14-b. Error, empty refund list, and first successful ID | `tests/test_store.py` | `Store.issue_refund`, `Store.list_refunds` |
| `test_R15a_accepts_summary_boundaries_and_optional_order` | R15-a. Summary lengths 1, 199, and 200 and optional order link | `tests/test_store.py` | `Store.create_ticket`, `Store.list_tickets` |
| `test_R15b_refuses_invalid_summary_or_missing_order` | R15-b. Invalid summary lengths and unknown order with no ticket added | `tests/test_store.py` | `Store.create_ticket`, `Store.list_tickets` |
| `test_R16a_validates_ticket_category_and_priority` | R16-a. Allowed values and refusals without new records | `tests/test_store.py` | `Store.create_ticket`, `Store.list_tickets` |
| `test_R17a_assigns_sequential_ticket_ids` | R17-a. Two IDs in order and both tickets listed | `tests/test_store.py` | `Store.create_ticket`, `Store.list_tickets` |
| `test_R18a_isolates_store_state_and_ids` | R18-a. Independent records and first IDs in two stores | `tests/test_store.py` | `Store`, `Store.create_ticket`, `Store.issue_refund`, `Store.list_tickets`, `Store.list_refunds` |

## 7. Risks

- A broad masking rule could alter order IDs, SKUs, or prices. Compare the full output with the expected masked string.
- Using the wrong delivery date or a strict upper-bound comparison could reject valid claims. Exercise both boundaries with explicit store dates.
- Mutating state during a check or failed issuance could skip refund IDs or leave extra records. Inspect the records and next assigned ID after refusals.
- Shared mutable state could leak records or sequence numbers between stores. Verify independent first IDs and lists in two instances.

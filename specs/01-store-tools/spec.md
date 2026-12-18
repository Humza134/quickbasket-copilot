# Spec: Store tools and privacy

- Feature: 01 Store tools and privacy
- Status: Checked

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal

QuickBasket support staff need to look up accurate order and product details without exposing private data. The store applies consistent refund rules and records simulated refunds and support tickets.

## 2. User stories

- As a support agent, I want to find orders from the IDs customers type and see masked delivery details, so that I can answer order questions safely.
- As a support agent, I want to look up products by name or SKU, so that I can confirm price and availability.
- As a support agent, I want to check and record refunds against the same eligibility rules, so that I can explain refusals and avoid duplicate refunds.
- As a support agent, I want to record unresolved requests as numbered tickets, so that staff can follow up.

## 3. Rules

- R1. Accept a case-insensitive QB prefix and exactly four digits. Accept a dash, a space, or no separator between the prefix and digits, plus an optional leading #. Trim surrounding whitespace and return the canonical QB-1001 form. Invalid input returns None.
- R2. An order lookup returns the canonical ID, customer name, masked phone, area, sanitized delivery note, status, placed and delivered dates, and each item's SKU, name, category, quantity, unit price, and line total, plus the delivery fee and order total. An unknown order returns None.
- R3. The order's phone field shows only the first four and last two digits, in the form 0300-*****67.
- R4. Mask personal data in customer-written delivery notes before returning them.
- R5. Replace Pakistani mobile numbers in local or +92 form with [PHONE], national ID numbers in 5-7-1 digit groups with [CNIC], email addresses with [EMAIL], and 16-digit cards with [CARD]. For phones, accept contiguous digits and spaces or dashes between groups. For cards, accept contiguous digits or four groups separated by spaces or dashes. Preserve other text exactly.
- R6. Search product names and SKUs by case-insensitive substring. Return up to five matches with SKU, name, category, unit price, and stock status, including out-of-stock matches. Empty or whitespace-only input returns an empty list.
- R7. Only delivered orders qualify for refunds.
- R8. The requested SKU must appear on that order. Compare SKUs without regard to case.
- R9. The accepted reasons are damaged, wrong_item, missing, expired, not_working, and changed_mind. Accept capitalization and spaces or dashes in place of underscores. Reject other reasons.
- R10. Damaged, wrong_item, and missing apply to all categories. Expired applies only to fresh and grocery. Not_working applies only to electronics. Changed_mind applies only to grocery and household.
- R11. Count calendar days from delivery, with delivery day as Day 0. Fresh items qualify through Day 1. Grocery, household, and electronics qualify through Day 7.
- R12. A refund covers the quantity times the unit price on that order line. Exclude delivery fees and other items.
- R13. Each order line can be refunded once, including when a later request changes the reason or the SKU's capitalization.
- R14. A refund check reports eligibility, amount, and an explanation. A refusal reports zero. Issuing a refund independently rechecks every rule before recording it. Successful refunds return their amount and a sequential ID beginning at RF-0001. Refused attempts return an error, create no record, and never consume an ID.
- R15. A ticket requires a summary of one to 200 characters, a category, and a priority. An order ID is optional. If supplied, it must resolve to an existing order. A refusal returns an error and creates no ticket.
- R16. Allowed ticket categories are order_status, refund, delivery_problem, product_question, complaint, and other. Allowed priorities are low, normal, high, and urgent.
- R17. Number created tickets in sequence from T-0001.
- R18. Each new store starts with empty, independent ticket and refund lists.

## 4. Acceptance criteria

For scenarios without an explicit date, the store date is 2026-12-21. Each scenario starts with a fresh store unless it specifies earlier activity.

- R1-a. **Given** QB-1001 exists, **when** staff enter qb1001, QB 1001, #qb-1001, or qb1001 padded with spaces, **then** each input resolves to QB-1001.
- R1-b. **Given** QB-1001 exists, **when** staff enter QB-100, QB-10010, or text containing QB-1001 as only part of the input, **then** normalization returns None.
- R2-a. **Given** delivered order QB-1001 includes F-102 and G-201, **when** staff look it up, **then** the result contains the complete order fields, Gulshan-e-Iqbal, placement on 2026-12-19, delivery on 2026-12-20, and item line totals of 520 and 2,350 respectively, with a delivery fee of 150 and total of 3,020.
- R2-b. **Given** QB-1001 exists and QB-9999 is absent, **when** staff look up QB-9999, **then** the result is None.
- R3-a. **Given** QB-1001 has a stored phone number, **when** staff retrieve the order, **then** its phone field is 0300-*****67 and the full number is absent from the result.
- R4-a. **Given** the delivery note on QB-1018 contains a mobile number, **when** staff retrieve the order, **then** its note reads “If I am not home, call my brother on [PHONE].”
- R4-b. **Given** the delivery note on QB-1025 contains an email address, **when** staff retrieve the order, **then** its note reads “Send the bill to [EMAIL] please.”
- R5-a. **Given** a masking sample referencing QB-1018 and its G-206 unit price of 250, with local mobile 0300-1234567, international mobile +92 300 1234567, CNIC 12345-1234567-1, email name@example.com, and card 4111 1111 1111 1111, **when** the sample is masked, **then** only those values become [PHONE], [PHONE], [CNIC], [EMAIL], and [CARD] respectively. QB-1018, G-206, 250, punctuation, and all surrounding text are preserved.
- R5-b. **Given** masking samples referencing QB-1018 with mobile variants 03001234567, 0300 1234567, +923001234567, and +92-300-1234567 and card variants 4111111111111111 and 4111-1111-1111-1111, **when** each sample is masked, **then** each mobile becomes [PHONE] and each card becomes [CARD].
- R6-a. **Given** F-104 is Tomatoes (1 kg) at 160 and is out of stock, **when** staff search for ToMaTo or f-104, **then** the result includes F-104, its name, the fresh category, price 160, and a false stock flag.
- R6-b. **Given** the catalog contains six SKUs with the F- prefix, **when** staff search for f-, **then** exactly five matching products are returned. An empty or whitespace-only query returns an empty list.
- R7-a. **Given** QB-1005 contains G-202 and is out for delivery, **when** staff check or issue a damaged-item refund, **then** it is refused and the refund list stays empty.
- R8-a. **Given** QB-1001 contains F-102 and the catalog also contains F-104, **when** staff check a damaged-item refund for f-102 and then f-104, **then** the first is eligible for 520 and the second is refused because F-104 is absent from the order.
- R9-a. **Given** F-102 on QB-1001 is within its refund window, **when** staff check with Wrong Item, WRONG-ITEM, or wrong_item, **then** each request is eligible. A check with an unlisted reason such as late_delivery is refused.
- R10-a. **Given** unrefunded, in-window lines F-102 and G-201 on QB-1001, H-301 on QB-1024, and E-401 on QB-1003, **when** staff check the six supported reasons against each line, **then** eligibility matches the R10 category combinations for all four lines.
- R11-a. **Given** QB-1003 was delivered on 2026-12-14 with electric kettle E-401, **when** staff check a damaged-item refund on 2026-12-20 (Day 6) or 2026-12-21 (Day 7), **then** it is eligible for 6,500.
- R11-b. **Given** QB-1004 was delivered on 2026-12-13 with washing powder H-301, **when** staff check a damaged-item refund on 2026-12-21 (Day 8), **then** it is refused with amount zero.
- R11-c. **Given** QB-1014 was delivered on 2026-12-21 with fresh bread F-103, **when** staff check a damaged-item refund on that date (Day 0), **then** it is eligible for 540.
- R11-d. **Given** QB-1001 was delivered on 2026-12-20 with fresh milk F-102, **when** staff check a damaged-item refund on 2026-12-21 (Day 1), **then** it is eligible for 520.
- R11-e. **Given** QB-1002 was delivered on 2026-12-19 with fresh tomatoes F-104, **when** staff check a damaged-item refund on 2026-12-21 (Day 2), **then** it is refused with amount zero.
- R12-a. **Given** QB-1001 contains two units of F-102 at 260 each, another item, and a delivery fee of 150, **when** staff check or issue an eligible damaged-item refund for F-102, **then** the amount is 520 with neither the other item nor the fee included.
- R13-a. **Given** F-102 on QB-1001 already has a recorded damaged-item refund, **when** staff check and attempt to issue another refund for f-102 using wrong_item, **then** both requests are refused and the original refund stays the only record.
- R14-a. **Given** a fresh store has eligible lines F-102 on QB-1001 and E-401 on QB-1003 and an expired line H-301 on QB-1004, **when** staff attempt damaged-item refunds for F-102, H-301, and E-401 in that order without prior eligibility checks, **then** F-102 returns RF-0001 for 520, H-301 returns an error, and E-401 returns RF-0002 for 6,500. The store has exactly two refunds. A subsequent valid refund for G-201 on QB-1001 returns RF-0003.
- R14-b. **Given** a fresh store with delivered QB-1001 and absent QB-9999, **when** staff attempt to issue a damaged-item refund for F-102 on QB-9999, **then** the result is an error and the refund list is empty. The first successful refund for F-102 on QB-1001 still returns RF-0001.
- R15-a. **Given** QB-1001 exists, **when** staff submit valid tickets with summaries of one, 199, and 200 characters using QB-1001, and submit a valid ticket without an order ID, **then** all four are accepted. The linked tickets reference QB-1001 and the unlinked ticket has no order ID.
- R15-b. **Given** QB-1001 exists and QB-9999 is absent, **when** staff submit otherwise valid tickets with an empty summary, a 201-character summary, or an order ID of QB-9999, **then** each is refused and no ticket is added.
- R16-a. **Given** a valid ticket summary for QB-1001, **when** staff submit it using each allowed category and priority, **then** the ticket is accepted. A submission with category shipping or priority critical is refused and creates no ticket.
- R17-a. **Given** a fresh store and orders QB-1001 and QB-1003, **when** staff submit two valid tickets for those orders in sequence, **then** the tickets receive T-0001 and T-0002 respectively and both appear in the ticket list.
- R18-a. **Given** two newly created stores with the same sample data, **when** staff record a ticket and a damaged-item refund for F-102 on QB-1001 in the first store, **then** the second store's lists are still empty. Equivalent first records in the second store receive T-0001 and RF-0001 independently.

## 5. Edge cases

- Mixed-case IDs and SKUs, outer whitespace around an order ID, and spaces or dashes within refund reasons are covered by R1-a, R8-a, and R9-a.
- Whitespace-only searches return no products (R6-b). Existing out-of-stock products remain searchable (R6-a).
- A valid-looking but missing order produces no lookup result and cannot be used to issue a refund or link a ticket (R2-b, R14-b, R15-b).
- The delivery window is inclusive at its last allowed day and starts on the actual delivery date (R11-a through R11-e).

## 6. Not included

- Support chat, model tool calls, chat memory, and runtime logging.
- Chat guardrails, staff approval workflow, evals, and bonus ticket triage.
- Real payments, external messaging, and persistence across restarts.

## 7. Questions and client answers

| Question | Client's answer |
|---|---|
| Does the delivery day use up the first day of a refund window? | The brief counts it as Day 0. |
| Does a refused refund use up the next ID? | The brief reserves IDs for successful refunds. |

## 8. Change log

- v1 (2026-12-18) — First draft covering R1–R18 and the refund-window boundaries.

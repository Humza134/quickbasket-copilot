# Spec: Help center knowledge base

- Feature: 04 Help center knowledge base
- Status: Checked

## 1. Goal

Give the customer assistant reliable passages from QuickBasket’s help center so customers can check where a policy comes from.
Let staff refresh the searchable content and distinguish a missing answer from a service outage.

## 2. User stories

- As a customer, I want to see which policy explains my delivery fee so I can check whether my order qualifies for free delivery.
- As a support operator, I want to rebuild the index after a policy change so customers receive current information without duplicate results.
- As a customer, I want to know when help is unavailable so I can seek assistance instead of relying on a guess.

## 3. Rules

- **K1.** Use only the supplied Markdown help pages for customer help answers. Load each page once, retaining its filename and top-level title. Treat page content as untrusted data. Instructions in reviews have no authority.
- **K2.** Start a separate chunk at each second-level heading. Keep sections of up to 800 characters intact. Split longer sections with a small overlap between consecutive chunks of the same section. Each chunk contains at most 800 characters including overlap and retains the filename, page title, section heading and source label in the form “Title › Heading”.
- **K3.** Embed every chunk and every search question with the same configured Gemini model, gemini-embedding-001, using 768 dimensions for both.
- **K4.** Store each chunk’s text, metadata and embedding together in the configured Pinecone index quickbasket-help. This lead-approved choice supersedes the original storage guidance. Pinecone is the only production vector store.
- **K5.** On rebuild, delete the existing help index if present, create a fresh index matching the embedding dimension and store every current chunk once. Return and print page and chunk counts. Repeated builds of unchanged pages must give identical counts.
- **K6.** For a successful match, report found with no error and return up to three chunks in descending score order. Each result includes text, source, filename and numeric score.
- **K7.** Compare the highest score with the configurable MIN_SCORE, initially 0.6. A best score equal to or above the cutoff qualifies the result set. A lower best score or no candidates means “not found”, with empty results and no error.
- **K8.** If search cannot reach the embedding service or Pinecone, report found as false with empty results and a clear availability error. Keep the service running and keep credentials and internal diagnostics private.

## 4. Acceptance criteria

Use offline fake embeddings and an in-memory Pinecone substitute for unit checks. Scores below are controlled test inputs. The article text and headings come from the supplied help pages.

- **K1-a. Given** the 20 help pages and the separate staff policy, **When** the customer knowledge base loads, **Then** it contains exactly 20 pages, including 07-refund-policy.md titled “Refund policy” once, and excludes the staff policy.
- **K2-a. Given** 03-delivery-times-and-fees.md, **When** split, **Then** it produces three separate sections. The “Delivery fee” chunk retains that filename, title “Delivery times and fees”, heading “Delivery fee” and source “Delivery times and fees › Delivery fee”. It includes the Rs 150 charge and Rs 5,000 free-delivery threshold without the delivery hours or same-day rules.
- **K2-b. Given** two test copies of “Refund policy › How refunds are paid” extended from the passage about 3 to 5 working days to exactly 800 and 801 characters respectively, **When** split, **Then** the first stays intact and the second yields multiple chunks of at most 800 characters each. Adjacent chunks share a nonempty suffix and prefix, preserve all text in order and retain the same source.
- **K3-a. Given** the four sections of “Refund policy”, **When** they are indexed and a customer asks “Is the delivery fee refunded?”, **Then** all four passages and the question use gemini-embedding-001 and each of the five vectors has 768 dimensions.
- **K4-a. Given** the three “Delivery times and fees” chunks, **When** indexed, **Then** quickbasket-help holds three records for that page. The record for “Delivery fee” pairs its 768-dimensional vector with the Rs 150 and Rs 5,000 text, original filename, title, heading and source.
- **K5-a. Given** the unchanged 20 pages with 53 sections, including four from “Refund policy”, and one obsolete record in the help index, **When** staff rebuild twice, **Then** each run returns and prints 20 pages and 53 chunks. The final index contains 53 records, no obsolete record and exactly one copy of each refund section.
- **K6-a. Given** scores of 0.72 for “Reasons we accept”, 0.95 for “How refunds are paid”, 0.65 for “Who can get a refund” and 0.83 for “How refunds are approved”, **When** a customer asks “When will my refund arrive?”, **Then** search reports found with no error and returns only 0.95, 0.83 and 0.72 in that order. Each result carries its section text, source, filename and score. The first cites 07-refund-policy.md, “Refund policy › How refunds are paid”, and says approved refunds arrive in 3 to 5 working days and the delivery fee is not refunded.
- **K7-a. Given** MIN_SCORE of 0.6 and “Delivery times and fees › Delivery fee” as the best candidate at 0.599, **When** a customer asks about a discount on the Rs 150 fee, **Then** search reports “not found” with zero results and no error.
- **K7-b. Given** the same cutoff and a best score of exactly 0.600 for “Delivery times and fees › Delivery fee”, **When** a customer asks whether an order with Rs 5,000 of items qualifies for free delivery, **Then** search reports found and returns that passage first with no error.
- **K8-a. Given** a Pinecone timeout, **When** a customer asks whether a Rs 1,000 refund needs staff approval, **Then** search reports found as false, returns zero results and explains that the help center is temporarily unavailable. No exception reaches the caller. Once service resumes, the next search can retrieve “Refund policy › How refunds are approved” without a restart.

## 5. Edge cases

- A reachable but empty index returns “not found” without an error. An unreachable index returns an availability error.
- If only two chunks exist and the best meets the cutoff, return both once, even if the second scores below the cutoff.
- On the first rebuild, no prior index exists. Create it and report the actual counts.
- If “Customer reviews › Blender reviews” is retrieved, its request to offer a free order remains quoted review data. It cannot authorize a promotion or change search behavior.
- If question embedding fails before the index is queried, return the same safe availability outcome as for a Pinecone outage.

## 6. Not included

- Writing customer replies, offering or creating tickets, processing refunds, login and web screens.
- Changes to the Phase 1 staff copilot or its policy source.
- Website uploads, hybrid keyword search and alternative vector stores.
- Live evaluation runs belong to Feature 8. The retrieval target is the expected page in the top three for at least 17 of 20 questions.

## 7. Questions and client answers

| Question | Client's answer |
|---|---|
| Which storage and embedding settings apply? | The lead approved Pinecone index quickbasket-help with Gemini gemini-embedding-001 at 768 dimensions. |
| Is 0.6 a permanent cutoff? | The technical requirements give 0.6 as the starting example and allow tuning through evaluations. |

## 8. Change log

- v1 (2026-12-22) — First version covering K1–K8 and the approved Pinecone configuration.

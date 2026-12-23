# Spec: Help Center Knowledge Base (RAG)

- Feature: 08 Knowledge base (Phase 2, Feature 4)
- Status: Planned

> A spec says WHAT and WHY. No code, file names or libraries.

## 1. Goal
Build a retrieval-augmented knowledge base over the QuickBasket help center pages so the customer assistant can answer policy and product-care questions accurately, cite the exact page and section source, refuse weak matches with "not found", and never crash if the vector store is unavailable.

## 2. User stories
- As a customer, I want accurate answers to my questions about QuickBasket delivery, refunds, payments, and policies with a clear source reference (e.g. `Refund policy › How refunds are approved`).
- As a customer, if the help center does not cover my question or is temporarily unreachable, I want a clear "not found" or unavailability signal rather than a guessed or hallucinated answer.
- As a support engineer, I want a single command to rebuild the help center index cleanly without creating duplicate entries when run multiple times.

## 3. Rules

- **K1 (Single Source of Truth):**
  - The Markdown pages in the help center folder are the only source for help answers. Each page has a title and sections.

- **K2 (Chunking & Metadata):**
  - Pages are split into chunks at their section (`##`) headings.
  - Sections longer than 800 characters are split again into chunks of at most 800 characters with a small overlap.
  - Every chunk retains its page file name, page title, section heading, and combined source label (`Title › Heading`).

- **K3 (Consistent Embeddings):**
  - Every chunk is embedded using the configured embedding model, and every search query uses the same embedding model.

- **K4 (Vector Store Storage):**
  - Chunks and embeddings are stored in the configured Pinecone index (default `quickbasket-help`, using lowercase/hyphen naming).
  - The knowledge base module accepts injected vector client and embedding dependencies so tests run offline with an in-memory vector store.

- **K5 (Idempotent Index Rebuild):**
  - A rebuild command clears any existing vectors in the target index (or creates the index if missing and waits until ready), stores every chunk, and prints the number of pages and chunks indexed.
  - Running the rebuild command twice produces the exact same page and chunk counts with no duplicate vectors.

- **K6 (Top-3 Search Results):**
  - Searching the help center returns at most 3 best-matching chunks, ordered best-first, each with its text, source (`Title › Heading`), file name, and similarity score.

- **K7 (Minimum Score Cutoff):**
  - When no results exist or even the best chunk scores below the configured `min_score` cutoff, the search reports `found: false` and returns an empty `results` list instead of weak matches.

- **K8 (Graceful Error Handling):**
  - If the vector store or embedding service fails or is unreachable, the search returns `found: false`, an empty `results` list, and a clear `error` message without crashing.

## 4. Acceptance Criteria
1. `K1`: All 20 help Markdown pages load with `file` and `title` metadata.
2. `K2`: `split_pages` splits at `##` headings, enforces `max_chars=800`, and sets `file`, `title`, `heading`, and `source` (`"Title › Heading"`).
3. `K3`–`K5`: `build_index` indexes all chunks cleanly, returns `{"pages": int, "chunks": int}`, and leaves zero duplicates when run twice.
4. `K6`: `HelpSearch.search` returns up to 3 results sorted best-first with `text`, `source`, `file`, and `score`.
5. `K7`: `HelpSearch.search` returns `{"found": False, "results": [], "error": None}` when best score < `min_score` (or query is empty).
6. `K8`: `HelpSearch.search` catches backend failures and returns `{"found": False, "results": [], "error": "<message>"}` without raising.
7. `K5` (CLI): `python -m copilot.cli rebuild-index` rebuilds the index and prints page and chunk counts.
8. All existing tests and at least 8 new knowledge base tests pass offline with zero network calls.

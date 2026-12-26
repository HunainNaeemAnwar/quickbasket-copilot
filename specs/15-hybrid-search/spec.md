# Spec: Hybrid Search (Keyword + Vector)

- Feature: 15 Hybrid Search (Phase 2 Bonus)
- Status: Planned

> A spec says WHAT and WHY. No code, file names or libraries.

## 1. Goal
Improve help center retrieval accuracy for exact terms (product names, SKU fragments, policy numbers, Urdu/Roman Urdu phrases, and specific keywords) by combining keyword relevance scoring (BM25) with semantic vector similarity search, while preserving all existing Phase 2 search contracts, score cutoffs, and error-handling guarantees.

## 2. User stories
- As a customer, when I ask about a specific item or policy term (such as "kettle", "CNIC", "Rs 1,000", or "aam sawalat"), I want the exact matching help section to rank at the top even if semantic embeddings alone score it borderline.
- As a customer, when my question is completely unrelated to QuickBasket help pages, I still want the assistant to report "not found" rather than returning weak keyword or vector noise.
- As a developer, I want hybrid search to work offline with zero new external services or packages and keep every existing knowledge base test passing.

## 3. Rules

- **H1 (Keyword + Vector Fusion):**
  - Help search combines semantic vector similarity with BM25 keyword relevance over the help center chunks.
  - Both signals are normalized to `[0.0, 1.0]` and combined with configurable weights (default `0.7` vector, `0.3` keyword).

- **H2 (Exact-Term Recall & Top-3 Ordering):**
  - Vector search retrieves a broader candidate pool (up to 10 chunks) and merges it with top BM25 keyword matches (deduplicated by chunk identity) before ranking.
  - The final output returns at most 3 results ordered best-first by combined hybrid score.

- **H3 (Cutoff & Blank Query Preservation):**
  - Blank or whitespace-only queries return `found: false`, empty `results`, and `error: null`.
  - If the best combined hybrid score is below `min_score`, the search returns `found: false` and an empty `results` list (`K7`).

- **H4 (Vector Store Error Safety):**
  - If the underlying vector store fails or raises an error, the search immediately returns `found: false`, empty `results`, and a clear `error` message without falling back to partial keyword-only results (`K8`).

- **H5 (Zero-Dependency Offline Operation):**
  - Keyword indexing and BM25 scoring run in pure Python over the help chunks with no extra third-party dependencies and no network calls.
  - If no chunks or help folder are available, keyword scoring safely degrades to `0.0` without crashing.

## 4. Acceptance Criteria
1. `H1`–`H2`: Queries containing exact help keywords boost the matching chunk into the top 3 results and return scores in `[0.0, 1.0]` sorted descending.
2. `H3`: Unrelated queries below `min_score` and blank queries still return `{"found": False, "results": [], "error": None}`.
3. `H4`: Vector store failures still return `{"found": False, "results": [], "error": "<message>"}`.
4. `H5`: Missing help folder or empty chunk list does not raise an error.
5. All existing Phase 1 and Phase 2 tests (`K1`–`K8`) plus new hybrid search tests pass offline via `uv run pytest`.

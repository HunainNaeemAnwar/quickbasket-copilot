# Plan: Hybrid Search (Keyword + Vector)

- Feature: 15 Hybrid Search (Phase 2 Bonus)
- Spec: `specs/15-hybrid-search/spec.md`

## Architecture Overview
Add pure-Python Okapi BM25 keyword scoring to `copilot/knowledge.py` and fuse it with vector similarity scores inside `HelpSearch.search`, keeping the existing constructor signature and return schema 100% backward-compatible.

## Detailed Design

### 1. Tokenization & BM25 Index (`copilot/knowledge.py`)
- `_tokenize(text: str) -> list[str]`:
  - Extract lowercase alphanumeric tokens (`re.findall(r"[a-z0-9]+", text.lower())`) so English and Roman Urdu terms are tokenized uniformly.
- `_BM25Index`:
  - Built from a sequence of LangChain `Document` chunks.
  - Stores per-chunk token frequency counters (`Counter`), chunk lengths, average document length (`avgdl`), and inverse document frequency (`idf`) using standard Okapi BM25 (`k1 = 1.5`, `b = 0.75`).
  - `score(query: str) -> list[float]`: computes raw BM25 scores for all indexed chunks.
  - `normalized_scores(query: str) -> dict[tuple[str, str, str], float]`: normalizes non-zero scores by dividing by `max_score` so every score lies in `[0.0, 1.0]`, keyed by `(file, source, page_content)`.

### 2. `HelpSearch` Integration (`copilot/knowledge.py`)
- Extend `HelpSearch.__init__` with optional keyword-arguments (preserving positional compatibility):
  - `folder: str | Path = "data/help"`
  - `chunks: Sequence[Document] | None = None`
  - `vector_weight: float = 0.7`
  - `keyword_weight: float = 0.3`
- If `chunks` is provided, build `_BM25Index(chunks)`. Otherwise, if `Path(folder).is_dir()`, load and split pages (`split_pages(load_help_pages(folder))`) to build `_BM25Index`; if the folder does not exist, initialize an empty `_BM25Index([])`.
- In `HelpSearch.search(query)`:
  1. Return `{"found": False, "results": [], "error": None}` on blank queries (`K7b`).
  2. Query vector store with `similarity_search_with_score(query.strip(), k=10)` inside `try/except`. On any exception, immediately return `{"found": False, "results": [], "error": f"Help center is unavailable: {exc}"}` (`K8`).
  3. Compute normalized BM25 scores for `query.strip()`.
  4. Merge candidates from vector results and top BM25 matches (up to top 10 BM25 chunks with score > 0) using key `(file, source, text)`.
  5. Compute `hybrid_score = self._vector_weight * vec_score + self._keyword_weight * kw_score` (clamped to `[0.0, 1.0]`).
  6. Sort descending by `hybrid_score`, take top 3, check `best_score < self._min_score`, and format output identically to Phase 2 (`text`, `source`, `file`, `score`).

## Test Plan (`tests/test_knowledge.py`)
- `test_H1_hybrid_search_boosts_exact_keyword_match`: verify an exact keyword match is boosted in ranking when vector score alone is lower than a distractor.
- `test_H2_hybrid_search_merges_keyword_candidate_and_caps_at_3`: verify deduplication, `[0, 1]` score bounds, descending sort, and max 3 results.
- `test_H3_hybrid_search_respects_min_score_for_unrelated_query`: verify unrelated query with no keyword/vector match stays below `min_score`.
- `test_H4_hybrid_search_handles_missing_folder_gracefully`: verify `HelpSearch(..., folder="nonexistent")` works without crashing.

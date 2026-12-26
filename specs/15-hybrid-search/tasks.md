# Tasks: Hybrid Search (Keyword + Vector)

- Feature: 15 Hybrid Search (Phase 2 Bonus)
- Plan: `specs/15-hybrid-search/plan.md`

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] **Task 1 (`H1`–`H5`): Add offline hybrid search tests in `tests/test_knowledge.py`**
  - Files: `tests/test_knowledge.py`
  - Add `test_H1`–`test_H4` covering exact keyword boosting, candidate deduplication & top-3 ordering, `min_score` cutoff on unrelated queries, and missing-folder fallback.
  - Done when: New tests are written in `tests/test_knowledge.py` and fail before implementation (e.g. `TypeError` for new kwargs or missing hybrid behavior).

- [x] **Task 2 (`H1`–`H5`): Implement `_BM25Index` and hybrid fusion in `copilot/knowledge.py`**
  - Files: `copilot/knowledge.py`
  - Implement `_tokenize`, `_BM25Index`, and update `HelpSearch.__init__` and `HelpSearch.search` with weighted vector + BM25 score fusion while preserving `K6`, `K7`, and `K8`.
  - Done when: `uv run pytest tests/test_knowledge.py -v` passes all `K1`–`K8` and `H1`–`H4` tests.

- [x] **Task 3: Full regression check and finalize spec**
  - Files: `specs/15-hybrid-search/spec.md`, `specs/15-hybrid-search/tasks.md`
  - Run `uv run pytest -q` (entire offline suite passes with zero regressions) and mark `spec.md` Status as `Done`.

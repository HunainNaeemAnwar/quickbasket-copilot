# Tasks: Help Center Knowledge Base (RAG)

- Feature: 08 Knowledge base (Phase 2, Feature 4)
- Plan: `specs/08-knowledge-base/plan.md`

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [ ] **Task 1 (`K1`–`K8`): Write offline knowledge base tests in `tests/test_knowledge.py`**
  - Files: `tests/test_knowledge.py`
  - Cover `load_help_pages` (`K1`), `split_pages` heading & `max_chars=800` splitting (`K2`), `build_index` counts & idempotency (`K5`), `HelpSearch.search` top-3 ordering (`K6`), `min_score` cutoff (`K7`), error handling (`K8`), and `cli.py rebuild-index` (with mocked `get_embeddings`/`get_vector_client`).
  - Done when: `tests/test_knowledge.py` is written and fails with `ModuleNotFoundError` before `copilot/knowledge.py` exists.

- [ ] **Task 2 (`K1`–`K8`): Implement `copilot/knowledge.py`**
  - Files: `copilot/knowledge.py`
  - Implement `load_help_pages`, `split_pages`, `build_index`, and `HelpSearch` supporting both `InMemoryVectorStore` (offline tests) and `Pinecone` + `PineconeVectorStore` (production).
  - Done when: `uv run pytest tests/test_knowledge.py -v` passes all `K1`–`K8` unit tests (excluding CLI test if Task 3 is pending).

- [ ] **Task 3 (`K5`): Add `rebuild-index` command to `copilot/cli.py` and finalize spec**
  - Files: `copilot/cli.py`, `specs/08-knowledge-base/spec.md`, `specs/08-knowledge-base/tasks.md`
  - Add `rebuild-index` subcommand to `copilot/cli.py`, run `uv run pytest -v` (all tests pass), and mark `specs/08-knowledge-base/spec.md` Status as `Done`.

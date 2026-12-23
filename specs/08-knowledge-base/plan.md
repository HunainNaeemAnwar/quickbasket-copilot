# Plan: Help Center Knowledge Base (RAG)

- Feature: 08 Knowledge base (Phase 2, Feature 4)
- Based on: `specs/08-knowledge-base/spec.md`, `CLIENT-BRIEF-PHASE-2.md` (`K1`–`K8`), `TECH-REQUIREMENTS-PHASE-2.md` (Sections 3, 4, 8), `AGENTS.md` (Rule 14)

## 1. Architecture & File Changes

1. **`copilot/knowledge.py`** (new module):
   - Keep completely decoupled from `.env` / `copilot.config` (receive `client` and `embeddings` as parameters).
   - **`load_help_pages(folder: str | Path = "data/help") -> list[Document]`**:
     - Read all `*.md` files in `folder` sorted by filename.
     - Extract the first `# ` heading as `title` (fallback to filename stem if absent).
     - Return one `Document(page_content=text, metadata={"file": path.name, "title": title})` per file.
   - **`split_pages(pages: Sequence[Document], max_chars: int = 800) -> list[Document]`**:
     - Use `MarkdownHeaderTextSplitter(headers_to_split_on=[("##", "heading")], strip_headers=False)` to split each page at `##` headings.
     - For any section whose content exceeds `max_chars`, split further with `RecursiveCharacterTextSplitter(chunk_size=max_chars, chunk_overlap=min(80, max_chars // 10))`.
     - Populate metadata on every chunk: `file`, `title`, `heading` (fallback to `title` if no `##` heading), and `source = f"{title} › {heading}"`.
   - **`_is_memory_store(client: Any) -> bool`**:
     - Helper to detect an offline test store (`hasattr(client, "similarity_search_with_score") and hasattr(client, "add_documents")`) vs a real `Pinecone` client.
   - **`build_index(client: Any, embeddings: Embeddings, collection: str = "quickbasket-help", folder: str | Path = "data/help") -> dict[str, int]`**:
     - Load pages and split into chunks.
     - If offline test store: call `client.clear()` (if present) and `client.add_documents(chunks)`.
     - If real `Pinecone` client:
       - Check `client.list_indexes().names()`. If `collection` does not exist, create a serverless index with `dimension=len(embeddings.embed_query("dimension check"))`, `metric="cosine"`, and poll `client.describe_index(collection).status["ready"]` until `True`.
       - Open `index = client.Index(collection)`. Check `index.describe_index_stats()` — if `total_vector_count > 0`, call `index.delete(delete_all=True)` (handling `NotFoundException` safely if namespace is empty) so re-runs never create duplicates.
       - Upsert via `PineconeVectorStore(index=index, embedding=embeddings).add_documents(chunks)`.
     - Return `{"pages": len(pages), "chunks": len(chunks)}`.
   - **`HelpSearch(client: Any, embeddings: Embeddings, collection: str = "quickbasket-help", min_score: float = 0.6)`**:
     - `search(self, query: str) -> dict[str, Any]`:
       - Return `{"found": False, "results": [], "error": None}` for blank queries.
       - Wrap vector search in `try/except Exception as exc:` so failures return `{"found": False, "results": [], "error": str(exc)}` without crashing.
       - Query top `k=3` via `client.similarity_search_with_score(query, k=3)` (for offline store) or `PineconeVectorStore(index=client.Index(self.collection), embedding=self.embeddings).similarity_search_with_score(query, k=3)` (for Pinecone).
       - Sort descending by score; if empty or `best_score < self.min_score`, return `{"found": False, "results": [], "error": None}`.
       - Otherwise return `{"found": True, "results": [{"text", "source", "file", "score"}, ...], "error": None}`.

2. **`copilot/cli.py`** (update):
   - Add `rebuild-index` subparser with optional `--folder` (default `"data/help"`) and `--index` (default `os.getenv("PINECONE_INDEX", "quickbasket-help")`).
   - In `main()`, call `load_dotenv()`, `get_embeddings()`, `get_vector_client()`, and `build_index(...)`, then print the indexed page and chunk counts.

3. **`tests/test_knowledge.py`** (new offline test suite):
   - Minimum 8 tests covering `K1`–`K8` and `cli rebuild-index` using `fake_embeddings()` and `memory_vector_store()` from `tests/fakes.py`.

## 2. Verification Plan
- `uv run pytest -v`: All 102 existing tests + all new `tests/test_knowledge.py` tests pass offline with zero network calls.

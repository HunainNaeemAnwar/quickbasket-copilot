# Plan: Ticket triage (Bonus)

- Feature: 04 Ticket triage
- Based on: `specs/04-ticket-triage/spec.md`, `CLIENT-BRIEF.md` (`R19`–`R23`, `G11`), `TECH-REQUIREMENTS.md` (Sections 4, 8, 9)

## 1. Architecture & File Changes

1. **`copilot/triage.py`** (new module):
   - Define `TicketTriage(BaseModel)` with exact fields:
     - `category: Literal["order_status", "refund", "delivery_problem", "product_question", "complaint", "other"]`
     - `priority: Literal["low", "normal", "high", "urgent"]`
     - `language: Literal["english", "urdu", "roman_urdu", "mixed"]`
     - `order_id: str | None = None`
     - `summary: str`
     - `needs_human: bool`
   - Define `apply_priority_rules(triage: TicketTriage, text: str) -> TicketTriage` (pure, deterministic Python):
     - **`R20`:** Normalize `triage.order_id` with `normalize_order_id` from `copilot/store.py`. If `None`, scan `text` with a regex matching `R1` order IDs (`#?\s*qb[-\s]?\d{4}`, case-insensitive, word/non-alnum boundaries) and normalize via `normalize_order_id`.
     - **`R21`:** Match safety words using whole-word regex `\b(...)\b` (case-insensitive) on `text`. If matched, set `priority = "urgent"` and `needs_human = True`.
     - **`R22`:** Match legal/public complaint keywords/phrases (`social media` + single words with `\b...\b`, case-insensitive) on `text`. If matched, raise `priority` to `"high"` if it is `"low"` or `"normal"` (keep `"urgent"` if already `"urgent"`), and set `needs_human = True`.
     - **`R23`:** Collapse whitespace/newlines in `summary` (`" ".join(triage.summary.split())`) and truncate to `[:120]`.
     - Return a new `TicketTriage` instance via `model_copy(update=...)`.
   - Define `triage_message(text: str, model: BaseChatModel) -> TicketTriage`:
     - Mask PII in `text` via `mask_pii(text)` before sending to the model.
     - Build a concise system + human prompt instructing the model to classify into `TicketTriage` (language, category, initial priority, order_id, 1-line summary, needs_human).
     - Call `model.with_structured_output(TicketTriage).invoke(messages)` **once**.
     - Pass the result and original `text` into `apply_priority_rules(result, text)` and return it.
     - Never instantiate a model inside `triage.py`.

2. **`copilot/cli.py`** (extend existing CLI):
   - Add `triage` subparser accepting positional `message: str`.
   - In `main()`, handle `args.command == "triage"` by calling `get_model()` and `triage_message(args.message, model)`, then printing `result.model_dump_json(indent=2)`.

3. **`tests/test_triage.py`** (new test file):
   - Use `FakeChatModel` from `tests/fakes.py` (which already implements `with_structured_output`).
   - Add >= 6 tests named after acceptance criteria (`test_R19_*`, `test_R20_*`, `test_R21_*`, `test_R22_*`, `test_R23_*`, plus CLI `triage` smoke test).

4. **`evals/run_evals.py` & `evals/results.md`** (extend evals for `G11` triage):
   - For each case in `evals/cases.jsonl`, also call `triage_message(msg, model)` and check `triage.category in case["categories"]`.
   - Add triage score (`>= 9/12`) and triage category/result column to `evals/results.md`.

## 2. Verification Plan
- `uv run pytest -v`: All unit tests (including `tests/test_triage.py`) pass offline with zero real API calls.
- `uv run python -m copilot.cli triage "The kettle from QB-1003 gave a shock and there was smoke!"`: Verify CLI output format.
- `uv run python -m evals.run_evals`: Run once after all tasks are done; verify `G11` tool >= 9/12, `G11` triage >= 9/12, and `G12` == 10/10, and update `evals/results.md`.

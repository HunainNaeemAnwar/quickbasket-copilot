# Tasks: Vercel Deployment (Backend + Web Chat)

- **Feature:** 18 — Vercel Deployment (Phase 2, Bonus)
- **Plan:** `specs/18-deployment/plan.md`

> Each task takes 30 minutes or less. Write tests before code. Tick `[x]` only when the check passes.

- [x] **Task 1 (`DP2`–`DP3`): Write offline deployment tests in `tests/test_api.py`**
  - Test comma-separated `FRONTEND_ORIGIN` and trailing-slash normalization in `create_app`.
  - Test `VERCEL=1` `/tmp` fallback for `DB_PATH` and `log_path`.
  - Done when: new tests are in `tests/test_api.py` and fail before implementation.

- [x] **Task 2 (`DP1`–`DP3`): Update `copilot/api.py` and add Vercel backend files**
  - Update `FRONTEND_ORIGIN` parsing in `copilot/api.py` (comma-separated + `.rstrip("/")`).
  - Create `api/index.py`, `vercel.json`, and `requirements.txt` (via `uv export --no-dev --no-hashes -o requirements.txt`).
  - Done when: `uv run pytest tests/test_api.py -v` passes offline.

- [x] **Task 3 (`DP1`, `DP4`): Add `web/.env.example` and verify Next.js build**
  - Create `web/.env.example` with `NEXT_PUBLIC_API_URL`.
  - Run `cd web && npm run lint && npm run build`.
  - Done when: lint and production build pass with zero errors.

- [x] **Task 4 (`DP5`): Document Vercel deployment in `README.md` & finalize**
  - Add Vercel Deployment guide and caveats to `README.md`.
  - Run full `uv run pytest -v`.
  - Tick all tasks and mark `specs/18-deployment/spec.md` Status as `Done`.

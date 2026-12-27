# Plan: Vercel Deployment (Backend + Web Chat)

- **Feature:** 18 — Vercel Deployment (Phase 2, Bonus)
- **Spec:** `specs/18-deployment/spec.md`

## 1. Architecture
Deploy two separate Vercel projects from the same repository:
1. **Backend Project** (Root Directory: `.`):
   - Entrypoint `api/index.py` exporting `app` from `copilot.api`.
   - `vercel.json` routing all paths `/(.*)` to `api/index.py`.
   - `requirements.txt` exported from `uv` (`uv export --no-dev --no-hashes -o requirements.txt`) for Vercel's Python builder.
   - When `VERCEL=1` is present in the environment, `api/index.py` sets default `DB_PATH=/tmp/quickbasket.db` (if unset) and `log_path=/tmp/copilot.jsonl` so SQLite and logging never fail on Vercel's read-only deployment filesystem.
2. **Frontend Project** (Root Directory: `web`):
   - Standard Next.js 16 build (`npm run build`).
   - Configured via `NEXT_PUBLIC_API_URL=https://<backend-project>.vercel.app`.
   - `web/.env.example` documents `NEXT_PUBLIC_API_URL`.

## 2. Backend CORS & Runtime Adjustments
- Update `copilot/api.py` `create_app`:
  - Parse `FRONTEND_ORIGIN` as a comma-separated list, stripping whitespace and trailing `/` from each origin.
  - Preserve existing `frontend_origin` parameter behavior for tests.
- Add offline tests in `tests/test_api.py` for:
  - Comma-separated `FRONTEND_ORIGIN` and trailing-slash normalization (`DP3`).
  - `api/index.py` `/tmp` fallback behavior when `VERCEL=1` (`DP2`).

## 3. Documentation & Verification
- Update `README.md` with a **Vercel Deployment** section covering:
  - Backend Vercel project setup & required environment variables (`GOOGLE_API_KEY`, `PINECONE_API_KEY`, `PINECONE_INDEX`, `EMBEDDING_MODEL`, `EMBEDDING_DIM`, `MODEL`, `STAFF_PASSWORD`, `FRONTEND_ORIGIN`, optional `LANGSMITH_*`).
  - Frontend Vercel project setup (`Root Directory: web`, `NEXT_PUBLIC_API_URL`).
  - Serverless caveats (ephemeral `/tmp` SQLite & in-memory sessions on cold starts).
  - Post-deploy smoke test (`/api/health`, login, chat, `/staff`).
- Verify `uv run pytest -v` and `cd web && npm run lint && npm run build`.

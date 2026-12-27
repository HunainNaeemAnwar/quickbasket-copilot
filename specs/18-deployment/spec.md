# Spec: Vercel Deployment (Backend + Web Chat)

- Feature: 18 Deploying the backend and the web chat online (Phase 2, Bonus)
- Status: Planned

> A spec says WHAT and WHY. No code, file names or libraries.

## 1. Goal
Deploy both the QuickBasket FastAPI backend and the Next.js customer & staff web application online on Vercel, so customers and staff can access the live platform over HTTPS while preserving all Phase 1 and Phase 2 security, privacy, and API contracts.

## 2. User stories
- As a customer, I want to open the QuickBasket web chat on a live public URL and log in, chat with streaming replies, view sources, and check my tickets.
- As a staff member, I want to open the password-protected staff web desk on the live URL to triage, reply to, and approve or reject tickets.
- As a security-conscious lead, I want all API keys, passwords, and PII to remain strictly on the server side (environment variables only, never in frontend bundles or version control), and CORS to allow only the configured frontend origin(s).

## 3. Rules

- **DP1 (Dual-Project Vercel Topology):** The backend and frontend are deployed as two separate Vercel projects from the same repository: the backend at the repository root and the frontend from the web directory.
- **DP2 (Read-Only Filesystem Safety):** On serverless platforms where the deployment filesystem is read-only, the backend defaults its runtime database and log paths to the writable temporary directory unless explicitly configured, so requests never crash with permission errors.
- **DP3 (CORS Origin Flexibility):** The backend accepts one or more comma-separated frontend origins and normalizes trailing slashes so browser requests from Vercel production or preview domains succeed without CORS mismatches.
- **DP4 (Zero Secrets in Frontend or Repo):** All secrets (AI keys, vector store keys, staff password, tracing keys) live only in Vercel project environment variables. The frontend only receives the public backend API base URL.
- **DP5 (Health & Offline Test Compatibility):** The backend exposes a working health endpoint on the deployed URL, and all existing offline tests continue to pass without network calls.

## 4. Acceptance Criteria
1. **DP1:** Backend serverless entrypoint and routing configuration exist at the repository root, and the frontend builds cleanly from the web directory.
2. **DP2:** When running in a Vercel serverless environment without explicit `DB_PATH` / `LOG_PATH` overrides, the backend writes runtime SQLite and JSONL logs to `/tmp` without crashing.
3. **DP3:** Automated offline tests verify that `FRONTEND_ORIGIN` supports comma-separated origins and strips trailing slashes.
4. **DP4–DP5:** No secrets appear in `web/`, deployment configs, or git-tracked files; `uv run pytest -v` and `npm run lint && npm run build` pass cleanly; and deployment steps are documented.

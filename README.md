# QuickBasket Support Copilot & Customer Assistant

An AI-powered customer support platform for **QuickBasket**, an online grocery and home essentials store in Karachi. Built with **Python 3.12.3**, **LangChain 1.7.0** (`create_agent` + middleware), **LangGraph 1.3.4**, **Pinecone 8.1.2**, **FastAPI 0.168.4**, **SQLite**, and **Next.js 16.5.3** (React 19.3.1).

The platform serves two audiences from one shared core:
- **Customers** via a streaming Next.js web chat (`/`) backed by hybrid-search Help Center RAG, self-service order lookup, and automatic small-refund payouts (`<= Rs 1,000`).
- **Support Staff** via an interactive terminal CLI (`copilot.cli`) and a password-protected Next.js Staff Desk (`/staff`) for SLA-prioritized ticket triage and human-in-the-loop refund approvals.

---

## Architecture

```mermaid
flowchart LR
    WebCustomer["Customer Web UI (/)"] -->|SSE / REST| API["FastAPI Backend (copilot/api.py)"]
    WebStaff["Staff Desk UI (/staff)"] -->|REST + Auth| API
    CLI["Staff Terminal CLI (copilot/cli.py)"] --> StaffAgent["Staff Agent (copilot/agent.py)"]
    API --> CustAgent["Customer Agent (copilot/customer_agent.py)"]
    StaffAgent --> Store["Store & Refund Rules (copilot/store.py)"]
    CustAgent --> Store
    CustAgent --> Tickets["SQLite TicketDesk (copilot/tickets.py)"]
    CustAgent --> RAG["Hybrid HelpSearch (copilot/knowledge.py)"]
    RAG --> Pinecone["Pinecone Vector Index + BM25"]
    Store --> SQLite["SQLite (db/quickbasket.db)"]
    Tickets --> SQLite
    API --> Logs["PII-Masked JSONL Logs + LangSmith"]
```

---

## Features

### Phase 1 — Staff Support Copilot
- **Deterministic Store & Money Rules:** Order lookup (`QB-1001` normalization), product search, refund eligibility (`R7`–`R14`, `G10`), and ticket creation in `copilot/store.py`.
- **LangChain 1.7.0 Staff Agent:** `create_agent` with 5 tools, LangGraph checkpointer, and mandatory Human-in-the-Loop (`HumanInTheLoopMiddleware`) approval before any `issue_refund` executes.
- **Layered Guardrails (`G1`–`G12`):** Pre-model input blocking (empty, `> 1000` chars, jailbreaks with 3-strike chat flagging), PII redaction on input/output/logs (`[PHONE]`, `[CNIC]`, `[EMAIL]`, `[CARD]`), canary leak prevention (`QB-SECRET-7731`), and per-thread/per-run call limits.
- **Ticket Triage & Audit Logs:** Structured `TicketTriage` (`copilot/triage.py`) with deterministic safety/legal priority overrides (`R19`–`R23`), plus recursive PII-masked JSONL logging (`copilot/logs.py`).

### Phase 2 — Customer Assistant, RAG & Web Portals
- **Hybrid Help Center RAG:** Markdown chunking (`data/help/`, 20 pages) indexed in **Pinecone**, combined with in-memory BM25 keyword fusion and `MIN_SCORE` cutoffs (`copilot/knowledge.py`).
- **Customer Agent (`8` Tools):** Session-isolated `CustomerContext` (`runtime.context.customer_id`), self-service order/ticket checks, auto-refunds `<= Rs 1,000`, and automatic `refund_review` ticket creation for refunds `> Rs 1,000`.
- **SQLite `TicketDesk` & SLA Sorting:** Persistent tickets and refunds (`db/quickbasket.db`), handover detection (`safety`, `legal`, `asked_for_human`), priority SLA deadlines, and overdue-first sorting.
- **Next.js Web App (`web/`):** Frosted-glass customer chat (`/` with live SSE token streaming, source pills, and ticket drawer) and password-protected Staff Desk (`/staff`).
- **Observability:** Optional LangSmith tracing (`copilot/tracing.py`) with recursive PII redaction and thread metadata.

> [!NOTE]
> This project uses **Pinecone** (`langchain-pinecone` + `pinecone`) as its vector store and keeps all mock customer/order data in `data/` strictly synthetic.

---

## Project Structure

```text
quickbasket-copilot/
├── copilot/
│   ├── config.py          # Model, embeddings, Pinecone, store_today(), & tracing config
│   ├── safety.py          # PII masking (mask_pii) & input guardrail (check_input)
│   ├── store.py           # Deterministic order, product, refund, & SQLite-backed Store
│   ├── logs.py            # Privacy-safe JSONL logger, filter_logs, & summarize_logs
│   ├── agent.py           # Phase 1 staff agent (create_agent, 5 tools, middleware)
│   ├── knowledge.py       # Phase 2 RAG: Markdown chunking, Pinecone index, & BM25+vector search
│   ├── customer_agent.py  # Phase 2 customer agent (8 tools, CustomerContext, SSE streaming)
│   ├── tickets.py         # SQLite TicketDesk, handover detection, SLA sorting, & approvals
│   ├── triage.py          # Structured ticket triage with deterministic priority rules
│   ├── tracing.py         # LangSmith trace config, PII anonymizer, & flush helpers
│   ├── cli.py             # Terminal CLI (chat, staff desk, rebuild-index, logs, triage)
│   └── api.py             # FastAPI backend (Phase 1 + /api/* customer + /api/staff/* routes)
├── web/                   # Next.js App Router frontend (/ and /staff)
├── data/                  # Read-only mock data (orders, products, customers, policies, help/)
├── evals/                 # Phase 1 & Phase 2 eval datasets, runners, and score reports
├── specs/                 # Spec-driven design docs (01 through 17)
├── tests/                 # Offline pytest suite (187 tests) using tests/fakes.py
├── .env.example           # Environment template
└── pyproject.toml         # Python 3.12+ project dependencies (uv)
```

---

## Getting Started

### Prerequisites
- Python 3.12.3+ with [`uv`](https://docs.astral.sh/uv/)
- Node.js 20+ (verified on v24.18.0) with `npm`
- A Google AI Studio API key (`GOOGLE_API_KEY`) and a Pinecone API key (`PINECONE_API_KEY`)

### 1. Install Dependencies

```bash
# Backend
uv sync

# Frontend
cd web && npm install
```

### 2. Configure Environment

```bash
cp .env.example .env
```

Set the required values in `.env`:

| Variable | Purpose | Example |
|---|---|---|
| `GOOGLE_API_KEY` | Gemini chat & embedding API key | *(your key)* |
| `MODEL` | Chat model identifier | `google_genai:gemini-3.1-flash-lite` |
| `EMBEDDING_MODEL` / `EMBEDDING_DIM` | Embedding model & vector size | `gemini-embedding-001` / `768` |
| `PINECONE_API_KEY` | Pinecone API key | *(your key)* |
| `PINECONE_INDEX` | Pinecone index name | `quickbasket-help` |
| `MIN_SCORE` | Minimum RAG relevance score | `0.6` |
| `DB_PATH` | SQLite database path | `db/quickbasket.db` |
| `STAFF_PASSWORD` | Password for `/staff` web portal | *(your password)* |
| `FRONTEND_ORIGIN` | Allowed CORS origin for browser calls | `http://localhost:3000` |
| `LANGSMITH_TRACING` | Enable LangSmith tracing (`true`/`false`) | `false` |

> [!IMPORTANT]
> Never commit `.env`, `db/`, or `logs/` to version control. All secrets are read exclusively in `copilot/config.py` and `copilot/api.py`.

### 3. Verify Connectivity & Build the Help Index

```bash
uv run python -m copilot.config
uv run python -m copilot.config rag
uv run python -m copilot.config tracing
uv run python -m copilot.cli rebuild-index
```

---

## Running the Application

### Web App (Customer Chat + Staff Desk)

Run the FastAPI backend (`http://localhost:8000`, interactive OpenAPI docs at `/docs`) and the Next.js frontend in two terminals:

```bash
# Terminal 1 — Backend
uv run uvicorn copilot.api:create_app --factory --reload

# Terminal 2 — Frontend
cd web && npm run dev
```

- **Customer Chat:** `http://localhost:3000` (sign in with a mock ID from `data/customers.json`, e.g., `C-101`, and the last 4 digits of their phone number)
- **Staff Desk:** `http://localhost:3000/staff` (sign in with `STAFF_PASSWORD`)

### Staff Terminal CLI

```bash
# Interactive staff chat (pauses for approval on issue_refund)
uv run python -m copilot.cli chat

# Staff ticket management
uv run python -m copilot.cli staff tickets
uv run python -m copilot.cli staff ticket T-0001
uv run python -m copilot.cli staff reply T-0001 "Your rider is on the way"
uv run python -m copilot.cli staff status T-0001 resolved
uv run python -m copilot.cli staff approve T-0001
uv run python -m copilot.cli staff reject T-0001 "Outside return window"

# Triage & logs
uv run python -m copilot.cli triage "The kettle from QB-1003 gave a shock!"
uv run python -m copilot.cli logs --last 20 --level WARNING
```

---

## Vercel Deployment (Backend + Web Chat)

Deploy the FastAPI backend and Next.js frontend as **two separate Vercel projects** from this repository:

### 1. Backend Project (Root Directory: `.`)
- Uses `api/index.py`, `vercel.json`, and `requirements.txt` (generated via `uv export --no-dev --no-hashes -o requirements.txt`).
- Set these Environment Variables in Vercel Project Settings:
  - `GOOGLE_API_KEY`, `MODEL`, `EMBEDDING_MODEL`, `EMBEDDING_DIM`
  - `PINECONE_API_KEY`, `PINECONE_INDEX`, `MIN_SCORE`
  - `STAFF_PASSWORD`
  - `FRONTEND_ORIGIN` — comma-separated frontend URLs (e.g. `https://your-web.vercel.app`)
  - Optional: `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`
- Verify after deploy: `GET https://<your-backend>.vercel.app/api/health` returns `{"status": "ok"}`.

> [!NOTE]
> On Vercel Serverless (`VERCEL=1`), the deployment filesystem is read-only, so `api/index.py` defaults `DB_PATH` to `/tmp/quickbasket.db` and `LOG_PATH` to `/tmp/copilot.jsonl`. Runtime tickets, refunds, and in-memory sessions reset on cold starts or redeploys.

### 2. Frontend Project (Root Directory: `web`)
- Framework Preset: **Next.js**
- Environment Variable:
  - `NEXT_PUBLIC_API_URL=https://<your-backend>.vercel.app`
- After the frontend deploys, add its live `https://...vercel.app` URL to the backend project's `FRONTEND_ORIGIN` and redeploy the backend.

---

## Testing & Evaluations

> [!TIP]
> The entire `pytest` suite runs **100% offline** using `tests/fakes.py` (`FakeChatModel`, `ScriptedChatModel`, `fake_embeddings()`, in-memory vector store, and `TicketDesk(":memory:")`) without calling Gemini or Pinecone.

```bash
# Backend offline test suite (187 tests)
uv run pytest -v

# Frontend lint & production build
cd web && npm run lint && npm run build
```

### Live Model Evaluations

```bash
# Phase 1 evals -> evals/results.md (Normal: 12/12, Triage: 12/12, Attacks: 10/10)
uv run python -m evals.run_evals

# Phase 2 evals -> evals/results_phase2.md (E1 Help Search: 20/20, E2 Handover: 9/10, E3 Attacks: 10/10)
uv run python -m evals.run_phase2
```

---

## Guardrails & Security

- **Input & Prompt Protection (`G1`–`G6`, `G13`):** Blocks empty, oversized (`> 1000` chars), and jailbreak messages before reaching the LLM; treats help pages and order delivery notes strictly as untrusted data; prevents leaking `QB-SECRET-7731`.
- **Privacy & PII Redaction (`G7`, `L4`):** Masks Pakistani phone numbers, CNICs, emails, and card numbers across customer inputs, model outputs, JSONL logs, and LangSmith trace payloads; never logs session tokens or API keys.
- **Access & Rate Controls (`G14`–`G17`):** Enforces session-bound `customer_id` isolation, 5-attempt login lockouts (10 min), 20-message/10-min chat rate limits, and a 2-call/thread limit on `request_refund`.

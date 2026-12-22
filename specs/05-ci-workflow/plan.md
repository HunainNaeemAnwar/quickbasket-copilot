# Plan: GitHub Actions CI Workflow (Bonus)

- Spec: `specs/05-ci-workflow/spec.md`
- Feature: 05 CI workflow

## Architecture & File Changes
1. **Workflow file:** `.github/workflows/test.yml`
   - **Triggers:** `on: [push, pull_request]`
   - **Runner:** `ubuntu-latest`
   - **Steps:**
     1. `actions/checkout@v4` — check out repository code.
     2. `astral-sh/setup-uv@v5` — install `uv` (with `enable-cache: true`) and set up Python `3.12`.
     3. `uv sync --locked` — install exact dependencies from `pyproject.toml` and `uv.lock` (including dev dependency `pytest`).
     4. `uv run pytest -v` — run the full offline test suite with zero environment secrets (`GOOGLE_API_KEY` not set).

## Verification
- Validate YAML syntax locally using Python (`yaml.safe_load`).
- Run `env -u GOOGLE_API_KEY -u REQUESTY_API_KEY -u MODEL uv run pytest` locally to prove the suite passes in a clean environment without `.env` overrides or API keys.

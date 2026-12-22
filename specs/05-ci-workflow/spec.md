# Spec: GitHub Actions CI Workflow (Bonus)

- Feature: 05 CI workflow
- Status: Done

> A spec says WHAT and WHY. No code, file names or libraries.

## 1. Goal
Every push and pull request should be verified automatically in a clean environment without relying on a developer's local machine or any live API key. This guarantees that all business rules, guardrails, and tests continue to pass before code is merged.

## 2. User stories
- As a developer, I want the test suite to run automatically whenever I push or open a pull request, so regressions are caught before review or merge.
- As a project lead, I want proof that the test suite installs cleanly from scratch and passes with zero API keys or secrets configured.

## 3. Rules
- **S8:** An automated CI workflow runs on every `push` and `pull_request`.
- It installs the project dependencies in a clean Python 3.12 environment and runs the full test suite.
- It must pass **without any API key** (`GOOGLE_API_KEY` or `.env` must not be required or configured).

## 4. Acceptance Criteria
1. A workflow definition exists in the repository's GitHub workflows folder.
2. It triggers on both `push` and `pull_request` events.
3. It sets up Python 3.12, installs locked project dependencies cleanly, and runs the full `pytest` suite.
4. No secrets, `.env`, or `GOOGLE_API_KEY` are referenced or required for the workflow to pass.
5. Running the exact same test command locally (`uv run pytest`) passes with zero real API calls.

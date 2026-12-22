# Tasks: GitHub Actions CI Workflow (Bonus)

- Feature: 05 CI workflow
- Plan: `specs/05-ci-workflow/plan.md`

> Each task takes 30 minutes or less. Tick [x] only when the check passes.

- [x] **Task 1 (`S8`): Create `.github/workflows/test.yml`**
  - Files: `.github/workflows/test.yml`
  - Configure `push` and `pull_request` triggers, `ubuntu-latest`, Python 3.12, `uv sync --locked`, and `uv run pytest -v` with no API keys or secrets.
  - Done when: `.github/workflows/test.yml` matches `specs/05-ci-workflow/plan.md` and passes YAML validation.

- [x] **Task 2 (`S8`): Verify offline test suite without API keys and finalize spec status**
  - Files: `specs/05-ci-workflow/spec.md`, `specs/05-ci-workflow/tasks.md`
  - Run `uv run pytest` without `GOOGLE_API_KEY` in the environment and confirm all tests pass.
  - Set `specs/05-ci-workflow/spec.md` Status to `Done` and tick all tasks.

# CLAUDE.md

This file provides guidance to Claude Code when working with code in this repository.

## Project Overview

PDA (Protein Deficients Anonymous) is a vegan collective liberation community platform. The Django backend is API-only (Django Ninja). The Vite + React + TypeScript frontend (Zustand + React Router + Axios + TanStack Query) handles all UI.

**Key design decisions:**
- No user self-signup — accounts are created when a vetter approves a join request
- Join requests are submitted publicly and routed to a vetting group via email
- The community calendar is publicly accessible; member-only details (location, links, RSVP) are gated behind login
- New users are redirected to `/onboarding` to set display name + password on first login
- Password resets redirect to `/new-password` (password only, no display name)

## Development Commands

```bash
make install          # Install dependencies (uv sync + pnpm install)
make run              # Run Django dev server on localhost:8000
make dev              # Run Django + Vite concurrently
make db-start         # Start local PostgreSQL via Docker
make db-stop          # Stop local PostgreSQL
make dev-sqlite       # Run Django (SQLite) + Vite — default for local dev (no Docker, per-worktree dev.db)
make run-sqlite       # Run Django against SQLite dev.db (auto-migrates + seeds)
make dev-db-init      # Migrate + seed the per-worktree SQLite dev.db
make dev-db-reset     # Delete and re-init the SQLite dev.db
make dev-pg           # Postgres + Vite — per-worktree DB; only when SQLite cannot verify Postgres features
make run-pg           # Run Django against per-worktree Postgres (auto-migrates + seeds)
make dev-pg-db-init   # Create + migrate + seed the per-worktree Postgres DB
make dev-pg-db-reset  # Drop and re-init the per-worktree Postgres DB
make migrate          # makemigrations + migrate
make seed             # Seed database with sample data (local dev)
# seed staging demo data on demand (roles/users/events); never prod:
#   railway run --environment staging python backend/manage.py seed_staging
make agent-test       # Run pytest (quiet)
make agent-test-since # Run pytest subset from git diff
make agent-lint       # Run ruff (lint + format; minimal output)
make agent-typecheck  # Run ty type checker (minimal output)
make agent-complexity # Run cognitive complexity check (minimal output)
make agent-check-private-modules # Fail on cross-package _module or cross-module _symbol imports
make agent-ci         # Full check suite (minimal output) — CI runs it; don't run it locally
make diff-coverage    # Tests + coverage; fail if lines changed vs origin/main are <80% covered
make agent-frontend-test      # Run Vitest suite (minimal output)
make agent-frontend-lint      # oxlint + oxfmt check (cheap pre-push)
make agent-frontend-typecheck # Run tsc --noEmit (plain output)
make frontend-types   # Regenerate API types from OpenAPI
make frontend-build   # Build Vite production bundle
```

Use `make test`, `make lint`, `make ci`, etc. for verbose output when debugging.

## Architecture

- **User** (`users/models.py`): `AbstractUser` with phone number as `USERNAME_FIELD`, UUID PK. Created only by join-request approval.

### API & Routes

Full API: see `/api/openapi.json` when the server is running. Run `make frontend-types` to regenerate `frontend/src/api/types.gen.ts`.

Routes: see `.claude/docs/routes.md`

User states and transitions (public rsvper → member → paused/archived): see `.claude/docs/user-states.md`; what each type can do: `.claude/docs/user-capabilities.md`

**State machines:** `User.membership_status` and `JoinRequest.status` change only through their model event methods (`user.archive(by=…)`, `join_request.approve(by=…)`, …), never by direct assignment or `.update()`. Rules: `.claude/rules/state-machines.md`; enforced by `backend/tests/test_state_transition_guard.py`.

## Environment

- **Dev database**: Prefer Docker-free per-worktree SQLite via `make dev-sqlite` / `make run-sqlite` (gitignored `dev.db` at the worktree root). Use per-worktree Postgres via `make dev-pg` / `make run-pg` **only when local verification depends on actual Postgres features** that SQLite cannot exercise — e.g. SSE live notifications (`/api/notifications/stream/` uses `pg_notify`; returns 503 on SQLite). One shared Docker Postgres container; each worktree gets its own database (name in gitignored `.dev-pg-db-name`). `make dev` / `make run` still use the shared `DATABASE_URL` from `.env` (typically `pda` on localhost:5432).
- **Prod database**: PostgreSQL via `DATABASE_URL`
- **Deployed on**: Railway. Web service settings (`pda` in production, `staging` in staging) live in `.railway/railway.ts` (Infrastructure as Code, partial `pda`). Until the cutover deletes `railway.json`, Railway still applies `railway.json` on every deploy, so change both together. Exception: `healthcheckPath` goes only in `.railway/railway.ts`, because the cron services also read `railway.json` and serve no HTTP. Railway does **not** read `.railway/` on deploy — preview with `railway config plan`, push with `railway config apply` against the linked environment. Every `pda` env var must be listed in `PRESERVED_VARIABLES` there (add new ones too) or apply deletes it.
- **Deploy flow:** `main` is the default branch. Pushes to `main` auto-deploy to Railway **staging** (Railway's GitHub integration watches `main` on the staging environment). Production deploys are **manual only** via GitHub Actions `workflow_dispatch` — Railway auto-deploy is disconnected on the production environment.
- **Manual Railway deploy (GitHub Actions):** `.github/workflows/deploy-railway.yml` — `workflow_dispatch` with choice `staging` | `production`; only `refs/heads/main`. Uses dockerized CLI image (digest pinned in the workflow; bump when upgrading CLI). The workflow runs `railway --version`, `railway whoami --json`, and `railway up --ci --verbose` so logs show token identity and CLI detail; **404 on upload** usually means `RAILWAY_PROJECT_ID`, `RAILWAY_SERVICE_NAME`, or `RAILWAY_ENVIRONMENT_*` does not match the Railway **project token's** project/environment (or the service slug is wrong). **Repository secrets:** `RAILWAY_TOKEN_STAGING`, `RAILWAY_TOKEN_PRODUCTION` (Railway **project tokens**, one per environment). **Repository variables:** `RAILWAY_PROJECT_ID`, `RAILWAY_SERVICE_NAME`, `RAILWAY_ENVIRONMENT_STAGING`, `RAILWAY_ENVIRONMENT_PRODUCTION`. **GitHub Environments:** `railway-staging`, `railway-production` — add required reviewers on production. **Governance:** `workflow_dispatch` visibility follows GitHub repo permissions (often write+); protect workflow edits with branch protection **require code owner review** on `.github/workflows/**` plus CODEOWNERS (example: `.github/workflows/ @your-org/your-team`).
- **Static files**: WhiteNoise
- **Required env vars**: `SECRET_KEY`, `DATABASE_URL`, `VETTING_EMAIL` (see `.env.example`)

## Standards

**Agents:** Don't run `make agent-*` checks or test suites while iterating. That includes `make agent-ci` and bare `pytest`/`vitest`. GitHub CI runs the full suite on every push. When you need to verify a change, run only the test files for the code you changed (e.g. `uv run pytest backend/tests/test_foo.py`, `pnpm vitest run src/foo.test.tsx`).

### response style
Be succinct — short, direct answers. Don't restate the task or summarize what you just did unless asked.

### comments
- Avoid verbose or redundant comments. Code should be self-explanatory; comments are the exception, not the default.
- Only add a comment when the code does **not** explain itself — i.e. the *why* is non-obvious: a hidden constraint, a subtle invariant, a workaround for a specific bug, or surprising behavior.
- Never write comments that restate what the code does (the "what"). `# increment counter` above `counter += 1` is noise.
- No multi-line comment blocks or multi-paragraph docstrings. Keep any comment to a single short line. The exception is a structured function docstring that documents params and return in a fixed format (e.g. `param(type): description` / `return(type): description`).

### frontend text casing
- All user-facing text in the frontend app must be **lowercase only** — labels, headings, buttons, placeholders, toasts, error messages, date formatting, etc.
- Use `.toLowerCase()` on any dynamic/format-driven strings (e.g. `date-fns` output).

### branch naming
Use hyphenated prefixes: `feat-slug`, `fix-slug`, `chore-slug` — not `feat/slug`.

## Agent Directives

1. **STEP 0 RULE**: Before ANY structural refactor on a file >300 LOC, first remove all dead props, unused exports, unused imports, and debug logs. Commit this cleanup separately.

2. **RENAMES**: When renaming or changing any function/type/variable, search separately for: direct calls, type-level references, string literals, dynamic imports, re-exports, and test files/mocks.

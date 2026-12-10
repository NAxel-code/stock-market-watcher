# Deployment, secrets and rollback

How TetraHedge is built, checked and deployed (#41).

## Path to production

| Step | Where | What has to pass |
|---|---|---|
| PR opened or updated | GitHub Actions *Test and Build Pipeline* | `backend-test` (ruff, pytest incl. the `api.gen.ts` contract check), `frontend-test` (eslint, typecheck, Vitest, `next build`, client-bundle secret check), `smoke` (the PR's API and web app run on the GitHub runner: the six-ticker smoke test `scripts/smoke_test.py`, then the Playwright suite `frontend/e2e`, which reports only until it has proven stable), `secret-scan` (gitleaks). `dependency-audit` reports only. |
| | GitHub Actions *CodeQL* | Python and TypeScript analysis. Findings appear under Security > Code scanning. |
| | Vercel (Git integration) | A preview deployment of the PR: check `Vercel`. No test loads it: every page it serves counts towards the plan's monthly CPU (Hobby: 4 h, shared with production; over it, Vercel pauses the site). |
| Merge to `master` | branch protection | The required checks above. |
| Push to `master` | Vercel | Builds production. With **Deployment Checks** turned on (see below), the production domain moves to it only after `backend-test` and `frontend-test` pass on that commit. |
| Production is live | GitHub Actions *Production smoke test* | The smoke test against production: check `production-smoke`. If it fails, the workflow opens (or comments on) an issue labelled `production-smoke`. |

The backend is the Vercel `backend` service (`vercel.json` sends `/api/*` to FastAPI). `backend/Dockerfile` and `docker-compose.yml` are for local runs only.

### Vercel Deployment Checks (set once, in the Vercel dashboard)

Project → Settings → **Deployment Checks** → add the GitHub checks `backend-test` and `frontend-test`.
- Production deployments are still built, but they are not given the production domain until those checks pass.
- *Force Promote* overrides this.
- Docs: https://vercel.com/docs/deployment-checks

## Rollback

If production is broken (the production smoke failed, or someone reports it):

1. **Dashboard, one click:** Vercel → Deployments → the last good production deployment → **Instant Rollback**.
2. **CLI:** `vercel rollback` (rolls back to the previous production deployment), or `vercel rollback <deployment-url>`. This needs a logged-in Vercel CLI linked to the project.
3. Then fix forward with a PR. An Instant Rollback keeps automatic production deploys paused until a deployment is promoted again (Vercel → Deployments → *Promote*), so promote the fixed deployment.
4. Close the `production-smoke` issue with a link to the fix.

## Secrets and runtime configuration

This lists **names only**. Values live in Vercel (Project → Settings → Environment Variables) or in GitHub (Settings → Secrets and variables → Actions). They never go in the repository, issues or logs.

### Vercel, Production and Preview

| Name | Used by | When missing |
|---|---|---|
| `JWT_SECRET_KEY` | backend: signs sessions and stream tickets | **Production and preview fail closed**: sign-in and stream tickets return an error instead of using a throwaway per-instance key. Local development still gets an ephemeral key. |
| `SEC_USER_AGENT` | backend: SEC EDGAR requests (US filings) | US filings show *Not connected* with the reason. |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_TOTP_SECRET` | backend: seeds the Group admin | No admin account is seeded. |
| `CORS_ORIGINS` | backend | Not needed on Vercel (same origin through the rewrite). Default: `http://localhost:3000`. |
| `DATABASE_PATH` | backend: SQLite file | See *Where data lives* below. |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | backend settings | Read into settings, but no code uses them today. |
| `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY` | frontend, **public**: inlined into the browser bundle | Never put a secret in a `NEXT_PUBLIC_` variable. CI fails if one has a secret-sounding name. |

### GitHub Actions

| Name | Used by |
|---|---|
| `VERCEL_AUTOMATION_BYPASS_SECRET` | The production smoke test, and local runs against protected Vercel deployments (Vercel → Deployment Protection → Protection Bypass for Automation). |
| `GITHUB_TOKEN` (automatic) | gitleaks, and the issue the production smoke test opens. |

Secret scanning and push protection are on for the repository.

## Where data lives (open decision)

`backend/app/db/store.py` keeps users, watchlists, portfolios, paper accounts and alerts in **SQLite**:
- With `DATABASE_PATH` set, it uses that file.
- On Vercel (`VERCEL` set) without it, it uses `/tmp/stockpulse.db`.

A serverless instance's `/tmp` is **ephemeral and not shared**. Saved state can disappear on a cold start, and two instances do not see each other's writes. The Supabase settings are not wired into the store. Until this is decided, treat production storage as best-effort. The decision is tracked in #46.

# Market Layers + Admin/User Auth Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Four market layers (Global/US/SGX/IDX) as `/[layer]/[page]` routes with a clean two-row header, admin/user login pages, Technical Desk admin-only (backend-enforced), IDX Lot Calculator removed.

**Architecture:** Layer lives in the URL. A shared `markets` module (frontend `src/lib/markets.ts`, backend `app/services/market_universe.py`) defines ticker→market and per-market universes. Global = union of the three. Auth extends the existing FastAPI JWT + SQLite store with a `role` column and a `require_admin` dependency.

**Tech Stack:** Next.js 16 App Router, TanStack Query, Zustand, Zod, Vitest; FastAPI, Pydantic v2, SQLite, pytest; yfinance + RSS.

**Spec:** `docs/superpowers/specs/2026-12-05-market-layers-admin-auth-design.md`

## Global Constraints

- Layers: `global | us | sgx | idx`. Pages: `overview portfolio watchlist movers map sectors screener calendar news macro models`.
- Market from ticker: `.JK` → IDX, `.SI` → SGX, no suffix → US, anything else (e.g. `.L`) → Global only.
- Roles: `'user' | 'admin'`; register always `user`; admin password min 12 chars; 401 without token, 403 non-admin.
- No fabricated numbers: missing sources render "Not connected / Belum terhubung".
- All new UI strings EN + ID via `src/lib/i18n.ts`.
- Backend API market query param values: `GLOBAL | US | SGX | IDX` (case-insensitive).

## Review Focus

1. Stale persisted user without `role` (old localStorage) → treated as non-admin, Desk hidden, no crash.
2. `?next=` open redirect (`//evil.com`, `https://…`) → ignored, falls back to overview.
3. Unknown layer/page in URL (`/jp/overview`, `/us/foo`) → 404, not crash.
4. Admin env set with short password → no admin created, error logged, app still starts.
5. Existing SQLite DB without `role` column → migrated on start, existing users become `user`.

---

### Task 1: Role column, admin seed, require_admin (backend)

**Files:** Modify `backend/app/db/store.py`, `backend/app/core/security.py`, `backend/app/core/config.py`, `backend/app/api/v1/auth.py`, `backend/app/api/v1/stocks.py`, `backend/app/models/schemas.py`, `backend/app/main.py`, `backend/.env.example`, `backend/app/db/migrations.sql`. Create `backend/tests/test_admin_auth.py`. Modify `backend/tests/test_api.py` (desk test uses admin token).

**Interfaces (produces):**
- `PersistenceStore.ensure_admin(email: str, password_hash: str) -> dict` ; `create_user(..., role: str = "user")`; user dicts include `role`.
- `security.create_access_token(user_id, email, role="user")`; `security.require_admin` FastAPI dependency → `dict[str,str]` claims.
- `security.seed_admin_from_settings(store) -> bool`.
- `POST /api/v1/auth/admin/login`; `AuthUserProfile.role: str = "user"`.
- Settings: `admin_email: str = ""`, `admin_password: str = ""`.

- [ ] Tests (`test_admin_auth.py`, isolated store fixture like `test_streaming_and_persistence.py`):
  - `test_legacy_db_gets_role_column` (create table without role, open store, user row has `role == "user"`)
  - `test_seed_admin_creates_and_updates` / `test_seed_admin_rejects_short_password`
  - `test_register_is_always_user` (extra `role: "admin"` in payload ignored)
  - `test_admin_login_rejects_user` (403) / `test_admin_login_accepts_admin` (200, `user.role == "admin"`)
  - `test_desk_requires_admin` (no token 401, user 403, admin 200 with patched service); same for `/backtest`
- [ ] Run → fail; implement; run full `pytest -q` → pass.

### Task 2: Login pages, role in store, Desk admin-only, remove IDX calculator (frontend)

**Files:** Create `src/app/login/page.tsx`, `src/app/admin/login/page.tsx`, `src/components/features/LoginForm.tsx`, `src/components/features/LoginForm.test.tsx`, `src/lib/safe-next.ts` (+test). Modify `src/types/stock.ts`, `src/stores/useUIStore.ts`, `src/lib/api.ts` (`loginAdminAccount`), `src/components/features/StockDetailClient.tsx`, i18n. Delete `IdxLotCalculator.tsx`, `IdxLotCalculator.test.tsx`, `AuthModal.tsx`; remove `stockpulse:open-auth` usages (navigate to `/login?next=`). README lines on the calculator.

**Interfaces:** `UserProfile.role?: 'user'|'admin'`; `useIsAdmin(): boolean` selector in store file; `safeNextPath(next: string|null|undefined, fallback: string): string`; `<LoginForm variant="user"|"admin" />`.

- [ ] Tests: `safeNextPath` rejects `//x`, `https://x`, `/\x`, accepts `/idx/news`; `LoginForm` admin variant has no register tab and calls admin endpoint; `StockDetailClient`/desk: tab hidden when role missing or `user`, shown for `admin`.
- [ ] Implement; `npx vitest run` + `npx tsc --noEmit` pass.

### Task 3: Layer routing + header

**Files:** Create `src/lib/markets.ts` (+test), `src/app/[layer]/layout.tsx`, `src/app/[layer]/[page]/page.tsx`, `src/components/layout/LayerPills.tsx`, `src/components/layout/AccountMenu.tsx`, `src/components/layout/PageTabs.tsx`, `src/components/features/SessionBar.tsx`, `src/middleware.ts` (redirect `/` via `sp_layer` cookie; legacy routes → `/global/<page>`). Rewrite `src/components/layout/Navbar.tsx`. Remove old route folders after their content moves into page components under `src/components/layers/`.

**Interfaces (`markets.ts`):**
```ts
export type Layer = 'global' | 'us' | 'sgx' | 'idx'
export type Market = 'US' | 'SGX' | 'IDX'
export const LAYERS: Layer[]; export const LAYER_PAGES: readonly LayerPage[]
export function isLayer(v: string): v is Layer
export function isLayerPage(v: string): v is LayerPage
export function getTickerMarket(t: string): Market | null   // null = other (.L)
export function layerToMarket(l: Layer): Market | null       // global → null
export function tickerInLayer(t: string, l: Layer): boolean  // global → true
export function layerApiParam(l: Layer): 'GLOBAL'|'US'|'SGX'|'IDX'
export function marketCurrency(m: Market): 'USD'|'SGD'|'IDR'
```
- [ ] Tests: `markets.test.ts` cases for each function; `LayerPills` links keep current page (`/us/screener` → `/idx/screener`), on `/stocks/BBCA.JK` IDX highlighted.
- [ ] Implement; tests + tsc pass.

### Task 4: Per-market backend data

**Files:** Create `backend/app/services/market_universe.py`, `backend/app/services/market_layers.py`, `backend/tests/test_market_layers.py`. Modify `backend/app/api/v1/market.py`, `backend/app/services/intelligence.py`, `backend/app/models/schemas.py`.

**Interfaces:**
- `market_universe.UNIVERSES: dict[str, list[UniverseItem]]` (`ticker, name, sector`), `parse_market(value: str) -> Literal["GLOBAL","US","SGX","IDX"]` (raises 400 on unknown), `tickers_for(market) -> list[str]`, `INDEX_FOR = {"US":"^GSPC","SGX":"^STI","IDX":"^JKSE"}`.
- Endpoints: `GET /market/movers?market=`, `GET /market/sectors?market=`, `GET /market/screener?market=&max_from_high=&min_change=&sector=`, and `market=` on `/news`, `/calendar`, `/macro`, `/models`. Global = union.
- [ ] Tests with `fetch_batch_quotes` patched: movers sorted by change desc and Global contains all three markets; sectors averages; screener filters; news items carry `market` tag and filter; `parse_market("JP")` → 400.
- [ ] Implement; pytest pass.

### Task 5: Layer pages wired to per-market data

**Files:** `src/components/layers/*Page.tsx` (Overview, Portfolio, Watchlist, Movers, Map, Sectors, Screener, Calendar, News, Macro, Models), hooks in `src/hooks/useLayerData.ts`, `src/lib/api.ts` fetchers. Portfolio/Watchlist filter by `tickerInLayer`. Currency: single-market layers render native currency; switcher only in Global.
- [ ] Tests: Watchlist filters by layer; Portfolio Global groups by market; existing page tests updated.
- [ ] `npx vitest run`, `npx tsc --noEmit`, `npm run lint`, `npm run build` pass; browser check of `/global/overview`, `/idx/screener`, `/us/news`, `/login`, `/admin/login`, stock page as guest vs admin.

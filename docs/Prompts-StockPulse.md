# StockPulse — AI Agent Prompts & Instructions Reference

> **Note:** StockPulse's runtime application (FastAPI backend + Next.js frontend) does **not** call any LLM APIs and therefore contains **no** in-app AI/LLM system prompts. This document consolidates all AI coding agent prompts, instruction files, and implementation specifications stored in the StockPulse repository. *(If you are looking for your personal chat history prompts from previous AI sessions, those are not stored inside the repository.)*

---

## 1. Root AI Agent System Instructions

**Source:** [`AGENTS.md`](file:///c:/Users/User/Documents/Project/stockpulse/AGENTS.md)

### Project Context
- **Project Name:** StockPulse
- **Type:** Serverless Real-Time Stock Market Watcher
- **Stack:**
  - **Frontend:** Next.js (App Router), Tailwind CSS, React Query, `shadcn/ui`, Magic UI
  - **Backend:** Python (FastAPI), Pydantic
  - **Database:** Supabase (PostgreSQL)
  - **Hosting / Deployment:** Vercel (Frontend), Google Cloud Run (Backend)
- **Structure:** Monorepo containing `frontend/` and `backend/` directories.

### Code Conventions
- **Frontend:** TypeScript in Strict Mode (`camelCase` for variables/functions, `PascalCase` for React components and types/interfaces). Use Functional Components with hooks and `shadcn/ui` components for all UI elements instead of raw HTML inputs/buttons. File naming: `kebab-case` for general files, `PascalCase.tsx` for components.
- **Backend:** Python 3.10+ with strict type hinting (`snake_case` for variables/functions, `PascalCase` for classes).
- **Import Ordering:**
  1. Standard libraries / React imports
  2. Third-party dependencies
  3. Internal absolute imports (`@/...` or `app/...`)
  4. Relative imports

### Architecture & Security Rules
1. **API Communication:** All frontend data fetching must go through `@tanstack/react-query`.
2. **Data Validation:** Use `Zod` on the frontend and `Pydantic` models for all backend API request/response schemas.
3. **Database:** All queries must go through the Supabase client or SQLAlchemy; never hardcode SQL strings.
4. **Environment Variables:** Store in `.env.local` (frontend) and `.env` (backend). **Never** hardcode API keys, secrets, or URLs in code.

### Testing & Error Handling
- **Frontend Testing:** Vitest + React Testing Library (`*.test.ts` / `*.test.tsx`).
- **Backend Testing:** `pytest` + `httpx` (`test_*.py`).
- **Coverage Target:** Minimum 80% coverage on new code.
- **Error Handling:** React Error Boundaries + `shadcn/ui` Toast notifications on the frontend; `HTTPException` with actionable `detail` messages on the backend.

---

## 2. Frontend Next.js Agent Rules

**Source:** [`frontend/AGENTS.md`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/AGENTS.md)

> Auto-generated Next.js agent instruction block:
> - This version of Next.js has breaking changes — APIs, conventions, and file structure may differ from standard training data.
> - Always read the relevant guide in `node_modules/next/dist/docs/` (resolved from `frontend/`) before writing code, and heed deprecation notices.
> - This block is maintained by `next dev` (`node_modules/next/dist/server/lib/generate-agent-files.js`). Keep it intact to avoid noisy uncommitted diffs.

---

## 3. Feature Specification Prompts & Plans

### 3.1 Institutional "Stock Desk" Technical Analysis Plan
**Source:** [`docs/superpowers/plans/2026-10-21-stock-desk-technical-analysis.md`](file:///c:/Users/User/Documents/Project/stockpulse/docs/superpowers/plans/2026-10-21-stock-desk-technical-analysis.md)

- **Feature:** Institutional Stock Desk Technical Analysis Report & Engine (`2026-10-21`)
- **Methodology:**
  - Stan Weinstein 4-Stage Analysis
  - Market Structure (`HH-HL` / `LH-LL`)
  - Volume Spread Analysis (VSA)
  - Chaikin Money Flow (CMF)
  - 3 Conditional Scenarios (20-bar forecast)
  - Actionable Trade Plan & Risk Psychology Guardrails
- **Backend Deliverables:** Pydantic schemas in `backend/app/models/schemas.py` (`StageInfo`, `TradePlan`, `ScenarioProjection`, `MarketStructure`, `VsaMetrics`, `MomentumMetrics`, `RelativeStrengthMetrics`, `AnalysisDeskResponse`) and analytical engine in `backend/app/services/technical_desk.py` with a 300s TTL cache.

### 3.2 Additional Project Specifications in `docs/`
- [`PRD-StockMarketWatcher-MVP.md`](file:///c:/Users/User/Documents/Project/stockpulse/docs/PRD-StockMarketWatcher-MVP.md) — Product Requirements Document
- [`Architecture-StockMarketWatcher.md`](file:///c:/Users/User/Documents/Project/stockpulse/docs/Architecture-StockMarketWatcher.md) — System Architecture
- [`TechDesign-StockMarketWatcher-MVP.md`](file:///c:/Users/User/Documents/Project/stockpulse/docs/TechDesign-StockMarketWatcher-MVP.md) — Technical Design
- [`Design-StockMarketWatcher.md`](file:///c:/Users/User/Documents/Project/stockpulse/docs/Design-StockMarketWatcher.md) — UI/UX Design Specification
- [`Security-StockMarketWatcher.md`](file:///c:/Users/User/Documents/Project/stockpulse/docs/Security-StockMarketWatcher.md) — Security Guidelines
- [`Workflow-StockMarketWatcher.md`](file:///c:/Users/User/Documents/Project/stockpulse/docs/Workflow-StockMarketWatcher.md) — Development Workflow & 4-Week Sprint Plan
- [`TestAndReview-StockMarketWatcher.md`](file:///c:/Users/User/Documents/Project/stockpulse/docs/TestAndReview-StockMarketWatcher.md) — QA & Review Checklist

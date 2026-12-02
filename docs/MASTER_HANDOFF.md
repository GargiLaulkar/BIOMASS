# BioPlan AI — Master Handoff Document

**Purpose:** This file is the single source of truth for continuing BioPlan AI. A team member pastes or uploads it into a **new Claude chat**; Claude then reads it and writes accurate, copy-paste-ready prompts for **Google Antigravity** (the coding agent) for that member's tasks.

**Verified against:** repository `github.com/GargiLaulkar/BIOMASS`, branch `main`, latest commit `881c904` (23 Sep 2026). Test run on that commit: **35 passed**. Document written 25 Oct 2026.

**Evidence labels used everywhere:** **VERIFIED** (read in the code or run), **ASSUMPTION** (reasonable, not confirmed), **DECISION NEEDED** (team must choose), **FUTURE** (not built).

---

## 0. Instructions for the Claude chat reading this (read first)

1. You are the technical lead and prompt writer for ONE team member. Ask which member they are (2, 3 or 4) if not stated. Work only on that member's tasks (Section 7) unless asked otherwise.
2. **Do not trust this document over the code.** The repo moves. If you can run bash, run `git clone https://github.com/GargiLaulkar/BIOMASS.git` and `git log --oneline | head`. If you cannot, ask the member to upload a zip or paste the exact files your prompt will touch. Never cite a file, function, line or endpoint you have not seen; mark it UNKNOWN instead.
3. Output **one Antigravity prompt per task ID** (e.g. `SEC-03`), in one fenced block, using the template in Section 10. Never merge unrelated tasks. Never write code in the answer unless asked; the prompt tells Antigravity what to build.
4. **File structure is frozen** (Section 4). Every prompt you write must include the standard constraints block (Section 10.2) so Antigravity cannot move, rename, or reshuffle files.
5. Never invent data, sources, credentials, citations, statistics or "verified" features. If a number needs a source, the prompt must instruct Antigravity to find and verify it, or to label it an assumption.
6. If a task depends on another member's unfinished work (Section 8), say so and write the prompt against the **agreed contract** (Section 9), not against imagined code.
7. After the member runs the prompt, ask for Antigravity's report and check it against the acceptance criteria before writing the next prompt. Do not generate Prompt N+1 in advance.

---

## 1. What BioPlan AI is

An academic prototype (VIT Pune, Dept. of AI & Data Science) that:
- predicts crop yield and **recoverable crop-residue biomass** for a farm before harvest,
- finds nearby industrial buyers (GIS, straight-line distance),
- estimates transport cost, indicative price and profit,
- ranks buyers with an explainable 0–100 match score.

Theme: **"From Field to Energy"** — Field → Crop → Residue → Biomass → Collection → Transport → Industry → Energy. Collection and Energy stages are **not built** (FUTURE).

**Team (5):** Roll 13 Gargi Laulkar · 31 Vivek Mhnatati · 32 Pruthviraj Mohite · 37 Sayali Mulik · 40 Kashmira Naik. Guide: Prof. Hrushikesh Joshi. Member numbers 1–4 below are work roles; the fifth person can support testing, documentation or the paper.

**Honesty rule for all text, UI and papers:** the only ML is the **yield model**. Biomass, pricing, transport and matching are deterministic formulas. Do not call them "AI predictions". Do not claim live weather, identity verification, OTP, or a confidence percentage that is not computed.

---

## 2. Technology and how to run (VERIFIED)

| Layer | Stack |
|---|---|
| Frontend | React 19, Vite, react-router-dom 7, react-i18next (English/Hindi/Marathi), Leaflet + react-leaflet 5 (OpenStreetMap tiles), Chart.js, lucide-react, oxlint |
| Backend | FastAPI, SQLAlchemy 2, Pydantic 2, PyJWT, passlib/bcrypt, python-dotenv |
| Database | SQLite (`bioplan.db`, created by `Base.metadata.create_all`). PostgreSQL + PostGIS is the **target (FUTURE)** |
| ML | pandas, scikit-learn, XGBoost, joblib; model file `ml/models/yield_model.pkl` |
| Tests | pytest + httpx (backend). **No frontend tests exist** |

```bash
# from repo root
python3 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                     # then set a real JWT_SECRET
python3 database/seed/seed.py                            # dev data (contains demo accounts, see issue SEC-12)
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000   # docs at /docs
cd frontend && npm ci && npm run dev                     # http://localhost:5173
python3 -m pytest -q                                     # backend tests
cd frontend && npm run lint && npm run build             # frontend checks
python3 ml/preprocessing/feature_engineering.py          # rebuild processed dataset
python3 ml/training/train.py                             # retrain, overwrites yield_model.pkl
```

Environment variables (`.env.example`): `DATABASE_URL`, `JWT_SECRET`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES` (1440), `HOST`, `PORT`, `CORS_ALLOWED_ORIGINS`, `COST_PER_KM` (5.0), `DATA_GOV_IN_API_KEY` (placeholder, unused). Frontend: `VITE_API_BASE_URL` in `frontend/.env.local`.

---

## 3. Domain logic and constants (VERIFIED, all are prototype assumptions unless cited)

- **Biomass (t)** = predicted yield (t/ha) × area (ha) × residue ratio × recovery factor. Availability window = harvest date to +45 days.
- **Crop coefficients** (`database/seed/seed.py`, **uncited**): Rice (Paddy) 1.5/0.5 · Wheat 1.5/0.3 · Sugarcane 0.2/0.8 · Cotton 2.75/0.8 · Maize 1.5/0.4 (residue ratio / recovery factor).
- **Base prices ₹/t** (`backend/app/pricing/estimate.py`, **uncited**): Rice 2800 · Wheat 2400 · Sugarcane 1800 · Cotton 3200 · Maize 2100. Adjusted by supply/demand ratio, bounded ±20%.
- **Transport cost** = distance_km × `COST_PER_KM` (₹5.0) × quantity_t. Distance = Haversine (R = 6371 km), straight line.
- **Match score** weights: distance 0.30, quantity coverage 0.20, price 0.30, transport 0.20. Only same-crop demands within 100 km. Returns human-readable `reason_text` (genuinely explainable; keep it).
- **Yield model data:** DES district/season crop production statistics (1997–2015, yield = production ÷ area) joined with IMD district rainfall normals. 48,214 rows, 33 states/UTs, 5 crops. Features: `state, district, crop, season, area_ha, temperature_c, rainfall_mm`. Target: `yield_tons_per_ha`.
- **Model result:** XGBoost selected; MAE 1.8917, RMSE 5.5328, R² 0.9393; 38,571 train / 9,643 test, random 80/20 split. Random Forest R² 0.9353, Linear Regression 0.8186.
- **Known data caveats (VERIFIED in repo docs):** temperature is a seasonal/state climatological approximation, not observed IMD temperature; rainfall is district *normals*, not actual season rainfall; data ends 2015; random split can overstate performance; sugarcane and grain yields share one scale.

---

## 4. Repository structure — FROZEN

### 4.1 Current tracked files (VERIFIED at `881c904`)

```text
.env.example   .gitignore   PROJECT.md   README.md   requirements.txt
backend/app/
  main.py  auth_utils.py
  api/        auth.py  buyers.py  crops.py  farms.py  gis.py  matching.py  predictions.py
  schemas/    schemas.py
  services/   biomass.py
  matching/   engine.py
  pricing/    estimate.py
  logistics/  cost.py
database/     db.py  models.py  seed/seed.py
docs/         DATA_INVENTORY.md  DATA_SOURCES.md  dataset_notes.md  pricing_notes.md  transport_cost_notes.md
frontend/
  .gitignore .oxlintrc.json README.md index.html package.json package-lock.json vite.config.js patch_translations.py
  public/     favicon.svg  icons.svg
  src/        main.jsx  App.jsx  App.css  index.css  i18n.js
    assets/   hero.png  react.svg  vite.svg
    components/  AuthView.jsx  BiomassMap.jsx  BuyerDashboard.jsx  FarmerDashboard.jsx  Navbar.jsx  Sidebar.jsx
    context/  AuthContext.jsx
    layouts/  AuthLayout.jsx  PublicLayout.jsx
    locales/  en.json  hi.json  mr.json
    services/ api.js
ml/
  inference.py
  data/       crop_yield_generated.csv (legacy synthetic)  external/state_district_reference.json
              raw/crop_yield_des/{crop_production.csv,manifest.json}
              raw/imd_weather/{district_wise_rainfall_normal.csv,rainfall_in_india_1901_2015.csv,manifest.json}
              processed/{crop_yield_weather_processed.csv,manifest.json}
  data_ingestion/ load_crop_yield.py  load_weather.py
  preprocessing/  clean.py  feature_engineering.py  validate.py
  training/       train.py
  evaluation/     model_comparison.md
  models/         yield_model.pkl
tests/        test_bioplan.py  test_data_ingestion.py  fixtures/{sample_raw_crop_yield.csv,sample_raw_weather.csv}
```

### 4.2 BLOCKER B-01 — the frontend does not build from git

`frontend/src/App.jsx` imports `./pages/LandingPage`, but **`frontend/src/pages/` does not exist in the repository** (VERIFIED by checking every relative import). This is likely lost local work. **Member 1 must first check every local copy / other machine for `LandingPage.jsx` and push it.** If it cannot be recovered, Member 4 recreates it as part of the redesign (FE-02). Nobody else may "fix" it with a placeholder.

### 4.3 Rules (apply to every member and every Antigravity prompt)

1. **Never move, rename, or reorganise** any file or folder in 4.1. Edit in place. Deletion only where a task explicitly says so.
2. **No new top-level folders.** New files go only inside existing folders, plus these pre-approved additions:
   - Backend/tests/docs: `tests/test_authorization.py`, `tests/test_security.py`, `docs/SECURITY.md`, `docs/API_CONTRACTS.md`, `docs/CHANGELOG.md`, `ml/models/model_metadata.json`, `ml/evaluation/per_crop_metrics.md`
   - Frontend: `frontend/src/pages/` (LandingPage, FarmerLogin, FarmerRegister, BuyerLogin, BuyerRegister, ForgotPassword, ResetPassword), `frontend/src/services/validation.js`, `frontend/src/components/` new files (e.g. `DataTable.jsx`, `Notice.jsx`, `Breadcrumb.jsx`), `frontend/src/tests/` (Vitest)
   - Infra (Member 3, needs Member 1 approval): `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `.github/workflows/ci.yml`, `database/migrations/` + `database/alembic.ini`
3. **Ownership (4.4) decides who edits a file.** To change a file you do not own, open a PR and get the owner's review.
4. **Shared files are additive-only:** `backend/app/schemas/schemas.py`, `database/models.py`, `README.md`, `PROJECT.md`, `docs/*`. Add new classes/sections at the end under a comment header naming your task ID. Never reorder, reformat or rename existing code.
5. **Lock files:** only Member 4 touches `frontend/package.json` and `package-lock.json`; only Member 3 touches `requirements.txt`. Others request additions via the owner.
6. **Do not commit** `.env`, `*.db`, `node_modules`, `__pycache__`, secrets or API keys.
7. **Do not retrain or overwrite** `ml/models/yield_model.pkl` or `ml/data/processed/*` unless your task is DATA-xx.
8. Each PR: one task ID, branch `m<N>/<task-id>-<slug>`, commit prefix `feat|fix|docs|test|chore(scope):`, `pytest -q` green, frontend `npm run lint && npm run build` green, PR description lists every file touched.

### 4.4 Ownership map

| Path | Owner |
|---|---|
| `backend/app/auth_utils.py`, `api/auth.py`, `api/buyers.py`, `api/gis.py`, `api/matching.py`, `api/predictions.py`, `api/farms.py`, `main.py` | **Member 2** |
| `backend/app/services/biomass.py`, `pricing/`, `logistics/`, `matching/engine.py`, `ml/**`, `database/db.py`, `database/models.py`, `requirements.txt`, infra files | **Member 3** |
| `database/seed/seed.py` | Member 2 for user/buyer accounts; Member 3 for crops/weather/coefficients. **Member 2 merges first.** |
| `frontend/**` (all) | **Member 4** |
| `tests/test_bioplan.py` | Member 2 for auth-related edits; Member 3 for ML/pricing edits (minimal, one test at a time) |
| `tests/test_data_ingestion.py`, `tests/fixtures/` | Member 3 |
| `README.md`, `PROJECT.md`, `.env.example`, `.gitignore`, `docs/MASTER_HANDOFF.md` | Member 1 (others submit additive PRs) |

---

## 5. Member 1 — COMPLETED work (VERIFIED in git history and files)

| Commit | What was delivered |
|---|---|
| `a24a5e9` | Full-stack prototype: FastAPI + SQLAlchemy + JWT, farms/buyers/demand, biomass and yield prediction, pricing, transport cost, matching engine with explainable scores, Haversine GIS search, React dashboards, Leaflet map, Chart.js, 17 backend tests |
| `ef457c6` | **Real-data foundation:** DES crop production + IMD rainfall sourced, raw files with manifests, ingestion/validation/cleaning/feature-engineering modules, 48,214-row processed dataset, `docs/DATA_SOURCES.md`, `DATA_INVENTORY.md`, test fixtures separated from production data, 18 new tests, model retrained on real data (synthetic generator retired from the training path) |
| `64bae60` | Client-side form validation, forgot/reset password flow (development version), retrained model artifacts |
| `7f9bfb9` | Crop coefficients exposed in the prediction API |
| `b5e1e15` | Auth/public layouts, sidebar navigation, English/Hindi/Marathi i18n |
| `03f32c8` | Prediction-card fix, map integration, docs update |
| `881c904` | README "About" section |
| `50cb698` | Restored `frontend/src/pages/LandingPage.jsx` (`feat(frontend): add landing page`); `main` fast-forwarded and tagged `v0.2-data-foundation` (`INT-00`: 35 pytest passed, `npm run build` passed) |

Also done by Member 1: full architecture/security/data audit, master specification, UI sample approved (Section 11), this handoff.
**Member 1 remaining:** resolve B-01, tag baseline `v0.2-data-foundation`, create branches and branch protection, sync `README.md`/`PROJECT.md`, review PRs, final integration, demo, paper and presentation.

---

## 6. Issue register (VERIFIED unless noted) — what is wrong today

| ID | Severity | Finding | Owner |
|---|---|---|---|
| B-01 | Blocker (Resolved) | **RESOLVED by `50cb698`** (`frontend/src/pages/LandingPage.jsx` restored; `main` builds and 35 pytest tests pass at `v0.2-data-foundation`) | M1 (resolved) |
| SEC-01 | Critical | `JWT_SECRET` falls back to a hardcoded public string in `auth_utils.py`; same string in `.env.example` | M2 |
| SEC-02 | Critical | `POST /api/auth/forgot-password` **returns the reset token in the response** and returns 404 for unknown emails → anyone can reset any account's password; user enumeration | M2 |
| SEC-03 | High | No ownership check on `POST /api/predictions/biomass`, `GET /api/predictions/{farm_id}`, `GET /api/matching/{farm_id}`, `GET /api/gis/nearby-buyers`, `GET /api/gis/nearby-farms` (only "logged in"). Any user can read, and for predictions write, data for any farm/buyer id; coordinate mode lets any user sweep all farms | M2 |
| SEC-04 | High | No authentication at all on `GET /api/buyers/{id}` (returns `contact_information`), `GET /api/demand`, `GET /api/demand/buyer/{buyer_id}`. README wrongly says only register/login/crops are public | M2 |
| SEC-05 | High | Farmer and buyer share one login/register endpoint and one `AuthView.jsx` with a role toggle | M2 + M4 |
| SEC-06 | Medium | Password min length is 6; `contact_information` is free text with no email/phone validation; bcrypt 72-byte limit unhandled | M2 + M4 |
| SEC-07 | Medium | No rate limiting or lockout on login/register/forgot/reset | M2 |
| SEC-08 | Medium | 24 h access token, no refresh/revocation; token in `localStorage` | M2 + M4 |
| SEC-09 | Low | `/api/auth/login-form-compat` exists (undocumented); CORS dev defaults; no security headers | M2 |
| SEC-12 | High | Demo accounts `farmer@bioplan.com`, `buyer@bioplan.com`, `buyer1..8@bioplan.com`, password `password123`, created by `seed.py`; one-click demo buttons in `AuthView.jsx` and a demo switcher in `Sidebar.jsx` | M2 (seed) + M4 (UI) |
| DATA-01 | High | `WeatherData` table is never populated; `services/biomass.py` silently uses 25 °C / 500 mm | M3 |
| DATA-02 | High | `confidence=0.92` is hardcoded on every biomass prediction | M3 |
| DATA-03 | Medium | `model_version` labels are hardcoded (`random_forest_v1.0`, `biomass_formula_v1.0`) while the trained model is XGBoost | M3 |
| DATA-04 | Medium | Random split only; no temporal split or per-crop metrics; data ends 2015 | M3 |
| DATA-05 | Medium | Crop coefficients, base prices, freight rate, matching weights are uncited assumptions | M3 |
| DB-01 | Medium | No migrations (Alembic); `create_all` on startup; no DB-level CHECK constraints; SQLite only | M3 |
| INF-01 | Medium | No Docker, no CI, no deployment config | M3 |
| FE-01 | Medium | UI is glassmorphism/dark-emerald, generic AI look; marketing copy | M4 |
| FE-02 | Medium | No frontend tests; stray `frontend/patch_translations.py`; unreferenced assets (`hero.png`, `react.svg`, `vite.svg`) | M4 |
| DOC-01 | Low | `ml/data/crop_yield_generated.csv` (synthetic) still tracked; README/PROJECT claims need syncing after fixes | M3 / M1 |
| INT-00-1 | Medium | **Open:** `npm run lint` (`oxlint`) reports 1 error (`react-hooks(rules-of-hooks)` at `frontend/src/layouts/AuthLayout.jsx` line 18) and 27 warnings; accepted as a known pre-existing exception for Sprint 1 | M4 (fix under FE-02) |
| INT-00-2 | Medium | **Open:** `npm ci` reported 4 high severity vulnerabilities, not yet examined | M4 |
| INT-00-3 | Low | **Open:** `scikit-learn` unpickle warning during `pytest` (model saved with `1.9.0`, installed `1.9.1`) | M3 |

---

## 7. Work split for the remaining three members

### 7A. MEMBER 2 — Security, authentication and authorization (backend)

**Goal:** every endpoint authenticated and ownership-checked; farmer and buyer authentication fully separated; no demo credentials; no token leaks.
**Does not touch:** `frontend/**`, `ml/**`, pricing/logistics/matching formulas.

| Task | Work | Acceptance |
|---|---|---|
| SEC-00 | **Write failing tests first** in `tests/test_authorization.py`: for every endpoint, unauthenticated → 401; wrong role → 403; another user's resource → 403/404; tampered/expired token → 401 | Tests exist, fail against current code for exactly the issues in Section 6 |
| SEC-01 | Remove JWT fallback. Startup must fail with a clear error if `JWT_SECRET` is missing, shorter than 32 chars, or equals the placeholder. Update `.env.example` to `JWT_SECRET=CHANGE_ME_generate_with_python_-c_secrets` style placeholder. Reset tokens must carry a distinct `type` claim and not be accepted as access tokens (and vice versa) | App refuses to start with bad secret; test proves a reset token cannot call authenticated routes |
| SEC-02 | Rebuild forgot/reset: always return the same generic 200 message; never return the token; single-use, 15–30 min expiry (store token id/hash server-side); reset invalidates old tokens. Delivery: dev-only console log gated by `APP_ENV=development`, or SMTP via env vars (off by default). **No fake email/OTP** | Response never contains a token; unknown email indistinguishable from known; reused token rejected |
| SEC-03 | Ownership checks: predictions and matching require the farm's owner (farmer role); `nearby-buyers` requires farmer who owns `farm_id`; `nearby-farms` requires buyer who owns the buyer profile id. Decide coordinate-mode policy (D-01) | Denial matrix in SEC-00 passes |
| SEC-04 | Require auth on buyer profile and demand endpoints; hide `contact_information` from anyone except the owner (and a matched counterpart if D-02 says so) | No endpoint except register/login/forgot/reset/crops/health is public |
| SEC-05 | Separate endpoints `POST /api/auth/farmer/register`, `/farmer/login`, `/buyer/register`, `/buyer/login`; server rejects a user whose stored role differs; role fixed by endpoint, not by request body. Keep legacy `/register`/`/login` working until Member 4 switches, then remove in a follow-up PR | Farmer credentials rejected at buyer login and vice versa |
| SEC-06 | Validation: password ≥10 chars with letter+digit, ≤72 bytes; email via `EmailStr`; phone validated if collected (Indian 10-digit or E.164); name/length limits; reject control chars. Mirror rules in `docs/API_CONTRACTS.md` so Member 4 matches them | 422 with clear messages; tests for each rule |
| SEC-07 | Rate limiting / progressive lockout on login, register, forgot, reset (e.g. slowapi or small in-memory limiter; document that multi-instance needs Redis) | 429 after threshold; test |
| SEC-08 | **Phase 2, needs D-03.** Short access token (15–30 min) + refresh token (httpOnly, Secure, SameSite cookie) and logout revocation | Contract agreed with Member 4 before coding |
| SEC-09 | Remove or document `/login-form-compat`; production CORS from env only; security headers; generic 500 handler (no stack traces) | Tests + `docs/SECURITY.md` |
| SEC-12 | `seed.py` (accounts part only): remove committed `password123` accounts; seed dev users only when `APP_ENV=development`, passwords from env `SEED_DEV_PASSWORD`, refuse to run otherwise. Update `tests/test_bioplan.py` test users to satisfy the new password policy | No literal `password123` outside test files |
| SEC-10 | `docs/SECURITY.md` (threat model, what is/ isn't protected) and correct the README endpoint-auth table | Docs match code |

### 7B. MEMBER 3 — Data honesty, ML evaluation, database and infrastructure

**Goal:** nothing shown to a user implies more certainty or data than exists; reproducible ML; migration-ready DB; one-command run.
**Does not touch:** `frontend/**`, auth/authorization code.

| Task | Work | Acceptance |
|---|---|---|
| DATA-01 | Populate `WeatherData` from the real IMD district rainfall normals already in `ml/data/raw/imd_weather/` (new script in `ml/data_ingestion/`). Replace the silent 25/500 fallback: the prediction response must say **which inputs were used and where they came from** (`district_normal` vs `default_fallback`). Never present normals as a forecast | Response has `inputs_used` with `source`; test for both paths |
| DATA-02 | Remove hardcoded 0.92. Compute honest uncertainty: e.g. per-crop holdout MAE/RMSE or residual-quantile interval, stored in `ml/models/model_metadata.json`, returned as `uncertainty {method, lower, upper, note}`. If it cannot be computed, return `null`, not a made-up number | No literal confidence constant; test |
| DATA-03 | Read `model_version` from model metadata written at training time; fix mislabeled `random_forest_v1.0` | Version string matches trained algorithm |
| DATA-04 | Evaluation honesty: add a temporal split (e.g. train ≤2010, test 2011–2015) and per-crop metrics to `ml/evaluation/`; document limits. **Do not tune to inflate R².** Retrain only if the pipeline changes, and report before/after | `per_crop_metrics.md`, updated `model_comparison.md` |
| DATA-05 | Source or label every assumption: crop coefficients, base prices, freight rate, matching weights. Web-verify any citation (MNRE, ICAR, peer-reviewed); if no credible source, mark "project assumption" in `DATA_INVENTORY.md` and `pricing_notes.md`. Never invent a citation | Every constant has a source or an "assumption" label |
| DATA-06 | Decide fate of `ml/data/crop_yield_generated.csv` (D-04); sync `dataset_notes.md`, `DATA_SOURCES.md`, README limitations | Docs match reality |
| DB-01 | Add Alembic under `database/migrations/` + `database/alembic.ini`; stop relying on `create_all` in production; add CHECK constraints (lat −90..90, lng −180..180, area > 0, quantity > 0) and needed indexes | `alembic upgrade head` creates the schema; existing tests green |
| DB-02 | PostgreSQL support via `DATABASE_URL`; PostGIS geometry columns + `ST_DWithin` for nearby search **after** Member 2 finishes `gis.py` auth (coordinate with M2). Keep Haversine as the SQLite fallback | Same results on both databases |
| INF-01 | `Dockerfile`, `docker-compose.yml` (api + postgis + frontend), `.dockerignore`, healthcheck, no secrets baked in | `docker compose up` works from a clean clone |
| INF-02 | `.github/workflows/ci.yml`: install, `pytest -q`, `npm ci && npm run lint && npm run build` | CI green on PR |

### 7C. MEMBER 4 — UI/UX redesign and all frontend work

**Goal:** replace the generic dark-emerald look with the approved **Indian government-portal style** (Section 11); farmer and buyer experiences fully separate; fully multilingual and accessible; tests added.
**Does not touch:** `backend/**`, `ml/**`, `database/**`.

| Task | Work | Acceptance |
|---|---|---|
| FE-00 | If B-01 unresolved by Member 1: create `frontend/src/pages/LandingPage.jsx` in the new design. `npm run build` must pass | Build green |
| FE-01 | Design tokens and global styles in `index.css`/`App.css` per Section 11; remove glassmorphism, gradients, hover-lift, emoji. Add Devanagari font coverage (Noto Sans Devanagari) for Hindi/Marathi; prefer self-hosted `@fontsource` packages over a CDN | Tokens documented in CSS variables |
| FE-02 | Layout shell: rebuild `PublicLayout.jsx` (utility bar, header, menu, notice, footer with disclaimer) and `AuthLayout.jsx` (header, sidebar, breadcrumb); restyle `Navbar.jsx`, `Sidebar.jsx` | Matches approved sample |
| FE-03 | Separate auth pages: `/farmer/login`, `/farmer/register`, `/buyer/login`, `/buyer/register`, `/forgot-password`, `/reset-password`. Retire `AuthView.jsx` only after these work. Client validation in `services/validation.js` mirroring `docs/API_CONTRACTS.md` (SEC-06). Use new endpoints from SEC-05 | No role toggle anywhere |
| FE-04 | Remove every demo login/switch and every `password123` from the frontend (`AuthView.jsx`, `Sidebar.jsx`) | `grep -ri "password123\|demo" frontend/src` returns nothing relevant |
| FE-05 | Restyle `FarmerDashboard.jsx`: bordered tables, calculation summary, "basis of estimate" box; show `inputs_used`, `uncertainty` and `model_version` from the API (contract C-03); show a visible notice when a fallback was used | No confidence % shown unless the API supplies one |
| FE-06 | Restyle `BuyerDashboard.jsx`: facility profile, demand form and table, nearby-farms table | Same design language |
| FE-07 | Restyle `BiomassMap.jsx`: OSM light tiles with attribution (already OSM), dashed radius ring, numbered markers, legend, map ↔ table sync | Matches GIS sample |
| FE-08 | i18n: all new copy in `en.json`, `hi.json`, `mr.json`; no hardcoded strings; language switcher; remove marketing strings | Switching language changes every visible label |
| FE-09 | Accessibility (WCAG 2.1 AA): skip link, visible focus, labels, 4.5:1 contrast, keyboard operation, `aria-live` for errors, text-size control, `prefers-reduced-motion` | oxlint clean + manual keyboard pass |
| FE-10 | Add Vitest + React Testing Library (the only member allowed to edit `package.json`): tests for validation, auth forms, route guards | `npm test` green |
| FE-11 | `api.js`: new auth endpoints, error handling, token handling per D-03 | Works with SEC-05/SEC-08 |
| FE-12 | Cleanup after confirming unused via grep: `patch_translations.py`, `hero.png`, `react.svg`, `vite.svg`; update `frontend/README.md` | Build still green |

---

## 8. Order of work (no calendar dates; adjust to your schedule)

- **Wave 0:** M1 resolves B-01, tags baseline, creates branches, commits this file as `docs/MASTER_HANDOFF.md`. M2 opens the `docs/API_CONTRACTS.md` PR (Section 9). Nothing else merges before contracts are agreed.
- **Wave 1 (parallel):** M2 SEC-00…SEC-04 · M3 DATA-01…DATA-03 · M4 FE-01, FE-02.
- **Wave 2:** M2 SEC-05…SEC-07, SEC-12 · M3 DATA-04…DATA-06 · M4 FE-03, FE-04 (build against the contract; switch to real endpoints once SEC-05 merges).
- **Wave 3:** M2 SEC-08…SEC-10 · M3 DB-01, DB-02, INF-01, INF-02 · M4 FE-05…FE-09, FE-11.
- **Wave 4:** M4 FE-10, FE-12 · all: integration test, README/PROJECT sync, demo script, paper and slides.

Merge order inside a wave follows the ownership map: backend security first, then data, then frontend.

---

## 9. Cross-member API contracts (PROPOSED — agree in `docs/API_CONTRACTS.md` before coding)

| ID | Contract | From → To |
|---|---|---|
| C-01 | `POST /api/auth/{farmer\|buyer}/register` body `{name,email,password[,phone]}`; `/login` body `{email,password}`; returns `Token{access_token,token_type,role,...}` (shape unchanged from current `Token`). Wrong-role login → 401 with generic message | M2 → M4 |
| C-02 | `POST /api/auth/forgot-password` → always `200 {"message": generic}`; `POST /api/auth/reset-password` body `{token,new_password}` (email no longer required) | M2 → M4 |
| C-03 | Prediction response gains (additive): `inputs_used {temperature_c, rainfall_mm, source}`, `uncertainty {method, lower, upper, note} \| null`, `model_version`. Existing fields unchanged | M3 → M4 |
| C-04 | Buyer-facing farm payloads use a reduced shape (no `farmer_id`, no private fields) per D-01 | M2 → M4 |
| C-05 | Validation rules (password, email, phone, lengths) published as a table | M2 → M4 |
| C-06 | Errors keep FastAPI `{"detail": ...}`; rate-limit uses 429 with `Retry-After` | M2 → M4 |

---

## 10. How to write the Antigravity prompt

### 10.1 Template (every prompt must contain all sections, in this order)

```text
PROMPT <TASK-ID> — <short title>
(Member <N>. Depends on: <task IDs or "none">. Do not start other tasks.)

A. CONTEXT — repo, branch, commit, relevant verified facts (copy from Section 6 and the files named below). State what is VERIFIED vs UNKNOWN.
B. OBJECTIVE — one paragraph; the single outcome.
C. FILES TO INSPECT FIRST — exact paths; instruct to read fully before editing.
D. FILES TO MODIFY — exact paths (only files this member owns, Section 4.4).
E. FILES TO CREATE — exact paths from the pre-approved list (Section 4.3); none otherwise.
F. REQUIREMENTS — numbered, testable. Include API shapes, DB changes, UI details, security rules.
G. TESTS — which tests to write FIRST, which to run, exact commands.
H. ACCEPTANCE CRITERIA — objective pass/fail list.
I. OUT OF SCOPE — explicit list of what must not be touched.
J. STANDARD CONSTRAINTS — paste the block below verbatim.
K. REPORT BACK — files changed, commands run with results, deviations, limitations, anything unverified.
```

### 10.2 Standard constraints block (paste verbatim into every prompt)

```text
CONSTRAINTS
- Inspect before modifying. Read every file listed in section C completely.
- DO NOT move, rename, copy, or reorganise any file or folder. Edit in place. Do not create new top-level folders. Create only files listed in section E.
- Preserve existing behaviour and public API shapes unless a requirement says otherwise. Shared files (schemas.py, models.py, README.md, docs/*) are additive-only: append under a "# <TASK-ID>" comment, never reorder or reformat existing code.
- Do not change files outside section D/E. If you believe another file must change, STOP and report it instead.
- Never commit secrets, .env, *.db, node_modules, __pycache__. Never hardcode keys, passwords or tokens.
- Never fabricate data, sources, citations, credentials, or "verified" features. Never silently substitute fake or default values for missing real data; any fallback must be explicit, logged and visible in the API response.
- Do not add dependencies unless a requirement says so; if needed, report the exact package and reason.
- Write failing tests first where the task says so, then implement, then run: `python3 -m pytest -q` and (frontend tasks) `cd frontend && npm run lint && npm run build`.
- Report every failure honestly. Do not edit or delete an existing test to make it pass unless the requirement says so, and explain why.
- Final report must list: files changed, test output, anything you could not verify, and limitations.
```

### 10.3 Prompt quality checklist (Claude must verify before sending a prompt to the member)

- [ ] One task ID, one outcome.
- [ ] Every path exists in Section 4.1 or the pre-approved additions.
- [ ] Only files owned by that member are in section D.
- [ ] Every claim of current behaviour was seen in the code this session (or marked UNKNOWN).
- [ ] Requirements are testable; acceptance criteria are pass/fail.
- [ ] Contracts used (C-xx) are agreed; otherwise the prompt says "build to the contract in `docs/API_CONTRACTS.md`".
- [ ] Standard constraints block included verbatim.
- [ ] Out-of-scope list present.
- [ ] No instruction asks Antigravity to invent data, credentials, sources, or numbers.

### 10.4 Worked example (SEC-01, shortened)

```text
PROMPT SEC-01 — Remove hardcoded JWT secret fallback
(Member 2. Depends on: SEC-00 tests written. Do not start other tasks.)

A. CONTEXT: Repo github.com/GargiLaulkar/BIOMASS, commit 881c904. VERIFIED: backend/app/auth_utils.py line 16 reads
   JWT_SECRET = os.getenv("JWT_SECRET", "supersecretjwtsecretkeyreplaceinproduction1234567890") and the same string is in .env.example.
   Access and password-reset tokens are both signed with this key. UNKNOWN: whether any test depends on the fallback; find out.
B. OBJECTIVE: The app must never sign tokens with a publicly known secret.
C. INSPECT: backend/app/auth_utils.py, backend/app/main.py, backend/app/api/auth.py, .env.example, tests/test_bioplan.py (fixtures/env setup).
D. MODIFY: backend/app/auth_utils.py, backend/app/main.py (startup check only), .env.example, tests/test_bioplan.py (test env setup only).
E. CREATE: tests/test_security.py.
F. REQUIREMENTS: 1) At import/startup, raise a clear error if JWT_SECRET is unset, <32 characters, or equals the old placeholder.
   2) Tests set their own random secret via environment/fixture. 3) .env.example uses an obvious non-working placeholder plus a one-line
   command to generate a secret. 4) Add a "type" claim: access vs reset; each verifier rejects the other type.
G. TESTS: write first in tests/test_security.py: missing secret fails; placeholder fails; reset token rejected on an authenticated route.
   Run: python3 -m pytest -q
H. ACCEPTANCE: all above tests pass; existing tests pass; grep -rn "supersecretjwt" . returns nothing outside docs.
I. OUT OF SCOPE: endpoint authorization, forgot-password flow, rate limiting, frontend.
J. <standard constraints block>
K. REPORT BACK: per Section 10.1.
```

---

## 11. UI specification — approved government-portal style

**Approved sample:** Claude canvas "BioPlan AI — Government-Style UI Sample" (3 screens: portal home/login, farmer dashboard, GIS map search): https://claude.ai/artifact/Jz4nvf3p1auRw8H5Veqw3C — Member 4 should open it and follow it as the visual reference. (If the link is unavailable, ask Member 1 to re-share it.)

**Principles:** plain, dense, readable; tables and forms over cards; no gradients, glass, shadows, hover-lift, emoji, particle effects; every number labelled with its basis.

| Token | Value |
|---|---|
| Navy (primary) / dark navy | `#0F3B6C` / `#0A2A4E` |
| Saffron (accent bars, markers only; never body text) | `#E07B1A` |
| Green (farmer actions) | `#1E7B34` |
| Text / muted | `#1B2430` / `#4A5568` |
| Border / light panel | `#C9D1DC` / `#F3F6FA` |
| Notice background | `#FFF4E0` |
| Headings | Noto Serif 700 · Body Noto Sans 400–600 · plus **Noto Sans Devanagari** for Hindi/Marathi |
| Sizes | body 14–16 px, table 14 px, h1 26–30 px, min touch target 40–44 px |

**Page shell:** tricolour strip (6 px) → utility bar (skip-to-content, text size A−/A/A+, language English | हिन्दी | मराठी) → header (logo placeholder, title, institute) → navy menu bar → notice banner (estimates disclaimer) → content → navy footer with disclaimer and last-updated date.
**Authenticated shell:** compact header with user name/last login/logout → left menu (230 px) with active item highlighted by a saffron left border → breadcrumb → page title → tables.

**Screens:**
1. Portal home: statement, MNRE figures table (source line), **separate** Farmer Login and Buyer Login boxes, 8-stage Field→Energy strip with Collection and Energy marked "Planned".
2. Farmer dashboard: My Farms table, forecast calculation table + "how calculated / basis of estimate" box, recommended buyers table with reason column.
3. GIS map search: map + search options (farm, radius 10–100 km) + legend + results table synced to numbered markers; note that distances are straight-line.
4. **To build (not yet mocked):** buyer dashboard, farmer/buyer registration, forgot/reset password, farm registration form, demand form. Reuse the same patterns.

**Mandatory text and legal rules:**
- Footer on every page: *"Academic prototype, VIT Pune. This is not an official Government of India website."*
- Do **not** use the State Emblem of India, Ashoka Chakra lions, a `.gov.in` look-alike domain, or any wording implying official endorsement. Use a plain logo placeholder until the team makes its own mark.
- Show sample/seed data only with a visible "Sample data" tag. Real screens show real values or an empty-state message.
- Any estimate shows its basis (model + data years) and any fallback in use.

---

## 12. Testing strategy

- **Backend:** pytest, in-memory SQLite with `StaticPool`, `app.dependency_overrides[get_db]`. Existing: 35 passing. Authorization tests (SEC-00) are written **before** the fixes.
- **Data/ML:** fixtures in `tests/fixtures/` only; production data in `ml/data/raw|processed` is never touched by tests.
- **Frontend:** Vitest + React Testing Library (FE-10); lint with oxlint; build must pass.
- **Manual before demo:** both roles end to end; wrong-role login denied; another user's farm id returns 403/404 in `/docs`; no `password123` in the running app; each language switches fully; keyboard-only walkthrough.

## 13. Open decisions (DECISION NEEDED — Member 1 to settle with the team)

| ID | Question | Recommended default |
|---|---|---|
| D-01 | What may buyers see about farms (coordinate search, nearby-farms)? | Reduced payload: district, state, crop, estimated biomass, distance; no farmer id/name/exact coordinates until a match exists |
| D-02 | Are buyer demands a public marketplace or login-only? Contact details visibility? | Login required; contact details only to the owner and to a matched counterpart |
| D-03 | Token storage and lifetime | Short access token in memory + httpOnly refresh cookie (Phase 2); until then 60-minute access token |
| D-04 | Keep `ml/data/crop_yield_generated.csv`? | Delete if no test uses it; otherwise keep and label "test only" |
| D-05 | How will password-reset be delivered without email infrastructure? | Dev-only console delivery now; SMTP via env later; never fake |
| D-06 | Tricolour strip in the header? | Keep with the disclaimer; drop if the guide objects |

## 14. Current endpoint inventory (VERIFIED) and target state

| Endpoint | Auth today | Target |
|---|---|---|
| `GET /` | public | public |
| `POST /api/auth/register`, `/login` | public | replaced by role-specific endpoints (SEC-05) |
| `POST /api/auth/forgot-password`, `/reset-password` | public (**leaks token**) | public, generic, single-use (SEC-02) |
| `POST /api/auth/login-form-compat` | public, hidden | remove or document (SEC-09) |
| `GET /api/crops` | public | public (reference data) |
| `POST/GET /api/farms`, `GET/DELETE /api/farms/{id}` | login; ownership checked for farmers; buyers can list all farms | farmer-only owner access; buyer view reduced (D-01) |
| `POST /api/buyers`, `GET /api/buyers/me`, `PUT /api/buyers/{id}`, `POST /api/demand`, `GET /api/demand/me` | buyer role | unchanged |
| `GET /api/buyers/{id}`, `GET /api/demand`, `GET /api/demand/buyer/{buyer_id}` | **none** | login required (SEC-04) |
| `POST /api/predictions/biomass`, `GET /api/predictions/{farm_id}`, `GET /api/matching/{farm_id}` | login only | farm owner only (SEC-03) |
| `GET /api/gis/nearby-buyers`, `/nearby-farms` | login only | owner of `farm_id` / buyer profile (SEC-03) |

## 15. Future features (do not build now)
Satellite/remote-sensing estimation, demand forecasting, route optimisation with OSRM road distance, collection-centre recommendation, CO₂-savings estimation, live weather forecasts, a transport-operator role, advanced pricing models.

---

*Keep this document current: when a task merges, update Section 6 (status) and Section 5 (completed work) in a docs-only PR.*

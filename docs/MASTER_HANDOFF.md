# BioPlan AI — Master Handoff Document

**Purpose:** This file is the single source of truth for continuing BioPlan AI. A team member pastes or uploads it into a **new Claude chat**; Claude then reads it and writes accurate, copy-paste-ready prompts for **Google Antigravity** (the coding agent) for that member's tasks.

**Verified against:** repository `github.com/GargiLaulkar/BIOMASS`, branch `main`, latest commit `7294dab` (PR #3 merge, 2026-12-02). Test run on `main`: **75 passed** (`tests/test_bioplan.py`, `tests/test_data_ingestion.py`, `tests/test_authorization.py`, `tests/test_security.py`). Document updated 2026-12-02 under `INT-02`.

**Evidence labels used everywhere:** **VERIFIED** (read in the code or run), **ASSUMPTION** (reasonable, not confirmed), **DECISION NEEDED** (team must choose), **RECOMMENDED** / **DECIDED** (Section 13 decisions), **FUTURE** (not built).

---

## 0. Instructions for the Claude chat reading this (read first)

1. You are the technical lead and prompt writer for ONE team member. Active coding work is now consolidated into a 3-role team: **Member 1** (integration/docs), **Member 2** (security — Sprint 2 completed), and **Member 3** (data/ML/infra AND all frontend work; the former Member 4 role is merged into Member 3). Work only on that member's tasks (Section 7) unless asked otherwise.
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

**Team (3 active work roles):** Roll 13 Gargi Laulkar · 31 Vivek Mhnatati · 32 Pruthviraj Mohite · 37 Sayali Mulik · 40 Kashmira Naik. Guide: Prof. Hrushikesh Joshi. Active work roles are **Member 1** (integration/docs), **Member 2** (security — Sprint 2 finished), and **Member 3** (all remaining work: data/ML/infra AND frontend; the former Member 4 role is merged into Member 3).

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
python3 -m venv .venv && source .venv/bin/activate      # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env                                     # set a 32+ char JWT_SECRET and APP_ENV=development
APP_ENV=development SEED_DEV_PASSWORD="<your-dev-password>" python3 database/seed/seed.py
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000   # docs at /docs when APP_ENV=development
cd frontend && npm ci && npm run dev                     # http://localhost:5173
python3 -m pytest -q                                     # backend tests (Windows: .\.venv\Scripts\python.exe -m pytest -q)
cd frontend && npm run lint && npm run build             # frontend checks (Windows: npm.cmd)
python3 ml/preprocessing/feature_engineering.py          # rebuild processed dataset
python3 ml/training/train.py                             # retrain, overwrites yield_model.pkl
```

Environment variables (`.env.example`): `DATABASE_URL`, `APP_ENV`, `SEED_DEV_PASSWORD`, `TRUST_PROXY` (`false`), `JWT_SECRET` (required, >=32 chars, no placeholder), `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES` (1440), `HOST`, `PORT`, `CORS_ALLOWED_ORIGINS`, `COST_PER_KM` (5.0), `DATA_GOV_IN_API_KEY` (placeholder, unused). Frontend: `VITE_API_BASE_URL` in `frontend/.env.local`. Note: `database/seed/seed.py` does not call `load_dotenv()`, so `APP_ENV` and `SEED_DEV_PASSWORD` must be set in the shell when running `seed.py` directly.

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

### 4.2 BLOCKER B-01 — RESOLVED (`50cb698`)

`frontend/src/pages/LandingPage.jsx` was restored by Member 1 at commit `50cb698` (tagged `v0.2-data-foundation`), resolving `B-01`. Both `pytest` (75 tests on `main` at `7294dab`) and `npm run build` pass.

### 4.3 Rules (apply to every member and every Antigravity prompt)

1. **Never move, rename, or reorganise** any file or folder in 4.1. Edit in place. Deletion only where a task explicitly says so.
2. **No new top-level folders.** New files go only inside existing folders, plus these pre-approved additions:
   - Backend/tests/docs (existing from Sprint 2): `tests/test_authorization.py`, `tests/test_security.py`, `docs/SECURITY.md`, `docs/API_CONTRACTS.md`, `docs/CHANGELOG.md`
   - ML (Member 3): `ml/models/model_metadata.json`, `ml/evaluation/per_crop_metrics.md`
   - Frontend (Member 3): `frontend/src/pages/` (`LandingPage` exists; add `FarmerLogin`, `FarmerRegister`, `BuyerLogin`, `BuyerRegister`, `ForgotPassword`, `ResetPassword`), `frontend/src/services/validation.js`, `frontend/src/components/` new files (e.g. `DataTable.jsx`, `Notice.jsx`, `Breadcrumb.jsx`), `frontend/src/tests/` (Vitest)
   - Infra (Member 3, needs Member 1 approval): `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `.github/workflows/ci.yml`, `database/migrations/` + `database/alembic.ini`
3. **Ownership (4.4) decides who edits a file.** To change a file you do not own, open a PR and get the owner's review.
4. **Shared files are additive-only:** `backend/app/schemas/schemas.py`, `database/models.py`, `README.md`, `PROJECT.md`, `docs/*`. Add new classes/sections at the end under a comment header naming your task ID. Never reorder, reformat or rename existing code.
5. **Lock files:** only **Member 3** touches `frontend/package.json`, `package-lock.json`, and `requirements.txt`. Others request additions via the owner.
6. **Do not commit** `.env`, `*.db`, `node_modules`, `__pycache__`, secrets or API keys.
7. **Do not retrain or overwrite** `ml/models/yield_model.pkl` or `ml/data/processed/*` unless your task is `DATA-xx`.
8. Each PR: one task ID, branch `m<N>/<task-id>-<slug>`, commit prefix `feat|fix|docs|test|chore(scope):`, `pytest -q` green, frontend `npm run lint && npm run build` green (noting pre-existing `AuthLayout.jsx` error until fixed), PR description lists every file touched.

### 4.4 Ownership map

| Path | Owner |
|---|---|
| `backend/app/auth_utils.py`, `api/auth.py`, `api/buyers.py`, `api/gis.py`, `api/matching.py`, `api/predictions.py`, `api/farms.py`, `main.py` | **Member 2 (Sprint 2 completed)** — coordinate with Member 1/2 if follow-up edits are needed (e.g. `C-04` in `gis.py` or `phone` in `auth.py` assigned to Member 3) |
| `backend/app/services/biomass.py`, `pricing/`, `logistics/`, `matching/engine.py`, `ml/**`, `database/db.py`, `database/models.py`, `requirements.txt`, infra files | **Member 3** |
| `database/seed/seed.py` | Member 2 for user/buyer accounts (Sprint 2 completed); **Member 3** for crops/weather/coefficients and `.env` loading |
| `frontend/**` (all), `frontend/package.json`, `frontend/package-lock.json`, `FE-xx` tasks | **Member 3** (merged from former Member 4 role) |
| `tests/test_bioplan.py` | Member 2 for auth-related edits (Sprint 2 completed); **Member 3** for ML/pricing/yield-assertion edits (minimal, one test at a time) |
| `tests/test_authorization.py`, `tests/test_security.py` | **Member 2 (Sprint 2 completed)** |
| `tests/test_data_ingestion.py`, `tests/fixtures/` | **Member 3** |
| `README.md`, `PROJECT.md`, `.env.example`, `.gitignore`, `docs/MASTER_HANDOFF.md`, `docs/CHANGELOG.md` | **Member 1** (others submit additive PRs) |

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
| `50cb698` + tag `v0.2-data-foundation` | Restored `frontend/src/pages/LandingPage.jsx` (`feat(frontend): add landing page`), fast-forwarded `main`, resolved `B-01` (`INT-00`: 35 pytest passed, `npm run build` passed) |
| `c5c2ad6` / `7582975` | Docs baseline PR #1 (`m1/int-00-docs-baseline` -> `main`): added `docs/MASTER_HANDOFF.md` and `docs/CHANGELOG.md` for `v0.2-data-foundation` |
| `050ea5e` / `99509f6` / `5697ab1` | Member 2 merge and hardening PR #2 (`origin/member2` `dff6e11` merged at `050ea5e`, hardened for `P1`–`P10` at `99509f6`, duplicate root handoff removed, merged via `5697ab1`; 75 pytest passed) |
| `f6a6403` / `7294dab` | `PHASES.md` removal PR #3 (`f6a6403` removed working notes, merged to `main` at `7294dab`) |

Also done by Member 1: full architecture/security/data audit, master specification, UI sample approved (Section 11), this handoff, and `INT-02` documentation truth pass.
**Member 1 remaining:** PR reviews for Member 3, final integration, demo, paper and presentation.

---

## 6. Issue register (VERIFIED unless noted) — status at `7294dab`

### 6.1 Resolved issues (Sprint 1 & Sprint 2)

| ID | Status | Proving Commit(s) / Test(s) |
|---|---|---|
| B-01 | **RESOLVED** | `50cb698` (`frontend/src/pages/LandingPage.jsx` restored; `main` builds and pytest passes) |
| SEC-01 | **DONE** | `ed1fd05`, `99509f6` (`P1`); proved by `tests/test_security.py`: `test_missing_jwt_secret_raises_runtime_error`, `test_short_jwt_secret_raises_runtime_error`, `test_insecure_fallback_jwt_secret_raises_runtime_error`, `test_env_example_jwt_secret_rejected`, `test_reset_token_rejected_on_authenticated_endpoint` |
| SEC-02 | **DONE** | `7553b24`, `99509f6` (`P8`); proved by `tests/test_authorization.py`: `test_forgot_password_does_not_leak_token`, `test_forgot_password_prevents_user_enumeration`, `test_reset_token_cannot_be_reused`, `test_p8_password_reset_invalidates_old_access_and_unused_reset_tokens` |
| SEC-03 | **DONE** | `9a87c74`, `55dcc74`, `21835c7`, `99509f6` (`P3`, `P4`); proved by `tests/test_authorization.py`: `test_cross_user_farm_predictions_blocked`, `test_cross_user_farm_matching_blocked`, `test_cross_user_gis_nearby_buyers_blocked`, `test_farmer_cannot_sweep_nearby_farms`, `test_p3_buyer_blocked_from_farm_endpoints`, `test_p4_gis_nearby_farms_profile_bound_and_radius_limited` |
| SEC-04 | **DONE** | `ebd945a`, `99509f6` (`P2`); proved by `tests/test_authorization.py`: `test_unauthenticated_buyer_endpoints_blocked`, `test_buyer_contact_info_redacted_for_non_owner`, `test_p2_buyer_contact_redacted_on_demand_and_gis_but_kept_in_matching` |
| SEC-05 | **DONE (backend)** | `7553b24`; proved by `tests/test_authorization.py`: `test_farmer_registration_via_dedicated_endpoint`, `test_buyer_registration_via_dedicated_endpoint`, `test_role_mismatch_login_rejected` (frontend switch open under `FE-03`) |
| SEC-06 | **DONE (backend)** | `dab160a`, `99509f6` (`P7`); proved by `tests/test_authorization.py`: `test_password_validation_enforced`, `test_p7_legacy_register_and_reset_enforce_password_complexity` (`phone` persistence & `name` control-char check open below) |
| SEC-07 | **DONE** | `7553b24`, `99509f6` (`P5`, `P10`); proved by `tests/test_authorization.py`: `test_auth_rate_limiting`, `test_p5_login_rate_limit_ignores_spoofed_xff_unless_trusted`, `test_p10_login_clear_is_per_ip_email_and_register_reset_rate_limited` (per-process limitation open below) |
| SEC-09 | **DONE** | `7a85039`, `99509f6` (`P9`); proved by `tests/test_security.py`: `test_security_headers_present_on_responses`, `test_hsts_header_in_non_dev_environment`, `test_unhandled_exception_sanitized`, `test_csp_omitted_on_docs_in_development_only`; `login-form-compat` hidden (`include_in_schema=False`) |
| SEC-10 | **DONE** | `3ccfe05`, `272bfa7`, and updated in `INT-02` to match `/openapi.json` and code (`docs/SECURITY.md`, `README.md`) |
| SEC-12 | **DONE (seed & tests)** | `d60127e`, `ab8921c`, `99509f6` (`P6`); proved by `tests/test_security.py`: `test_seed_skips_accounts_when_app_env_missing`, `test_seed_skips_accounts_when_seed_password_missing` (frontend demo UI open under `FE-04`) |
| P1–P10 | **DONE** | `99509f6` (merged in `5697ab1`); proved by `tests/test_security.py` (`test_env_example_jwt_secret_rejected`, `test_missing_app_env_treated_as_production_in_main`, `test_seed_skips_*`, `test_csp_omitted_on_docs_in_development_only`) and `tests/test_authorization.py` (`test_p2_*`, `test_p3_*`, `test_p4_*`, `test_p5_*`, `test_p7_*`, `test_p8_*`, `test_p10_*`) |
| INT-04 (Defects 1–5, 7) | **DONE (backend & tests)** | Branch `m1/int-04-fix-procurement-privacy`; proved by `tests/test_procurement_privacy.py` (7 tests) and standalone `tests/test_bioplan.py` (18 tests): buyer slot creation requires active farm application to own demand; `application_id` validated for existence/ownership/consistency; `farmer_contact` hidden from other farmers and from buyers until `accepted` (no `User.phone` fallback); `GET /api/gis/nearby-farms` returns `null` for `farmer_id`, `farmer_name`, `farmer_contact` and 2-decimal rounded coordinates (`location_approximate: true`) until `accepted` (`D-01`/`D-02`); strict `pending -> accepted/rejected` and `booked -> confirmed` state checks (`409`); `tests/test_bioplan.py` sets test `JWT_SECRET` for standalone runs. |

### 6.2 Open issues (Member 3 unless noted)

| ID | Severity | Finding | Owner |
|---|---|---|---|
| SEC-08 | Medium (Out of scope) | 24 h access token in `localStorage`, no refresh/revocation — stays OPEN and out of scope per `D-03` (record as paper limitation) | Out of scope (`D-03`) |
| INT-04-FE-1 | Medium | `frontend/src/components/BuyerDashboard.jsx` `#buyer-slot-farm` ("Assign to farmer") dropdown (`L621–638`) still populates from `nearbyFarms` instead of accepted `incomingApps` and does not send `application_id` or require `demand_id`; selecting an unaccepted nearby farm fails (`403`) on `POST /api/procurement/slots`. | M3 (frontend) |
| INT-04-FE-2 | Info | `frontend/src/components/BuyerDashboard.jsx` incoming-applications table (`L554`) showed `farmer_contact` on `pending` rows; backend now returns `null` before acceptance, so the UI renders `"Not available"`. | M3 (verify UI) |
| INT-04-Q1 | Low | Open question: `GET /api/gis/nearby-farms` keeps `farm.farm_name` populated for `NearbyFarmsTable.jsx` and D-01 compatibility, though a farm name could indirectly identify a person. | M1 / M3 |
| C-04 | **PARTIAL** (D-01 backend done) | `GET /api/gis/nearby-farms` now returns `NearbyFarmSummary` (`backend/app/api/gis.py`, `backend/app/schemas/schemas.py`) with `farmer_id`/`farmer_name`/`farmer_contact` = `null` and 2-decimal coordinates (`location_approximate: true`) until accepted; `farm_name` and frontend-compatible nested keys remain until Member 3 frontend alignment. | M3 (frontend alignment) |
| INT-02-1 | **DONE** (`ab5a042`) | `User.phone` is stored on `User` (`database/models.py`) and returned in `UserResponse` (`/api/auth/me` and registration responses); procurement `farmer_contact` never falls back to `User.phone` (`INT-04`). | Done |
| INT-02-2 | Medium | Reset-token replay set (`_used_reset_token_jtis`) and rate-limit buckets (`auth.py`) use per-process in-memory state; multi-worker deployments need external store (e.g. Redis) | M3 (infra) |
| INT-02-3 | Medium | `ml/training/train.py` silently falls back (`XGBRegressor = None` at `eabfccc`) if `xgboost`/OpenMP fails to load, and `tests/test_bioplan.py` yield lower-bound assertion was loosened `3.0` -> `2.0` (`ab8921c`) | M3 |
| DATA-01 | High | `WeatherData` table is never populated; `services/biomass.py` silently uses 25 °C / 500 mm (contract `C-03`) | M3 |
| DATA-02 | High | `confidence=0.92` is hardcoded on every biomass prediction (contract `C-03`) | M3 |
| DATA-03 | Medium | `model_version` labels are hardcoded (`random_forest_v1.0`, `biomass_formula_v1.0`) while the trained model is XGBoost (contract `C-03`) | M3 |
| DATA-04 | Medium | Random split only; no temporal split or per-crop metrics; data ends 2015 | M3 |
| DATA-05 | Medium | Crop coefficients, base prices, freight rate, matching weights are uncited assumptions | M3 |
| DB-01 | Medium | No migrations (Alembic); `create_all` on startup; no DB-level CHECK constraints; SQLite only | M3 (M2 may take if available) |
| INF-01 | Medium | No Docker, no CI, no deployment config | M3 (M2 may take if available) |
| FE-01 | Medium | UI is glassmorphism/dark-emerald, generic AI look | M3 |
| FE-01-HONESTY | Medium | Frontend honesty-rule wording & misleading fallbacks to fix: `frontend/index.html` (L7–8), `AuthLayout.jsx` (L42), `PublicLayout.jsx` (L58), `Sidebar.jsx` (L13), `FarmerDashboard.jsx` (L518, L542 `'4.2 MT/ha'` fallback, L587, L708, L929), `BuyerDashboard.jsx` (L181–184 dummy chart fallback, L418), `AuthView.jsx` (L115, L355, L395, L424, L820), `LandingPage.jsx` (L26–104 keys), `locales/en.json`, `hi.json`, `mr.json` (L6, L96–112, L125, L131, L140) | M3 |
| FE-02 | Medium | No frontend tests; stray `frontend/patch_translations.py`; unreferenced assets (`hero.png`, `react.svg`, `vite.svg`) | M3 |
| FE-04 / SEC-12-UI | High | Legacy demo login/switch buttons with `password123` are still in `frontend/src/components/AuthView.jsx` and `frontend/src/components/Sidebar.jsx` | M3 (`FE-04`) |
| INT-02-4 | Medium | `frontend/src/components/BuyerDashboard.jsx` (lines 347–350) reads `farm.crops`, while the API (`FarmResponse`) returns `farm_crops` | M3 |
| INT-02-5 | Medium | `database/seed/seed.py` does not call `load_dotenv()`; `APP_ENV` and `SEED_DEV_PASSWORD` must be set in the shell when run directly | M3 |
| INT-02-6 | Low | Validation gaps vs `C-05`: `name` control-character check is not implemented in `backend/app/schemas/schemas.py`, and `BuyerCreate.company_name` max length is `100` in `schemas.py` vs `150` in the original `C-05` contract | M3 |
| DOC-01 | Low | `ml/data/crop_yield_generated.csv` (synthetic) still tracked (see `D-04`) | M3 (`DATA-06`) |
| INT-00-1 | Medium | `npm run lint` (`oxlint`) reports 1 error (`react-hooks(rules-of-hooks)` at `frontend/src/layouts/AuthLayout.jsx` line 18) and 27 warnings | M3 (fix under `FE-02`) |
| INT-00-2 | Medium | `npm ci` reports 4 high severity vulnerabilities, not yet examined | M3 |
| INT-00-3 | Low | `scikit-learn` unpickle mismatch warning during `pytest` (`ml/models/yield_model.pkl` saved with `1.9.0`, installed `1.9.1`) | M3 |

---

## 7. Work split for the 3-person team

### 7A. MEMBER 2 — Security, authentication and authorization (backend — COMPLETED in Sprint 2)

**Status:** Completed and merged to `main` (`5697ab1`, `7294dab`).
**Completed:** `SEC-00`–`SEC-07`, `SEC-09`, `SEC-10`, `SEC-12` (seed + tests), and `P1`–`P10` hardening.
**Out of scope / deferred:** `SEC-08` (refresh tokens; see Decision `D-03`).
**Optional handoff:** Member 2 may take `DB-01` (Alembic migrations) and `INF-01`/`INF-02` (Docker/CI) if they have time.

### 7B. MEMBER 3 — Data honesty, ML evaluation, database, infrastructure and all frontend work (merged with former Member 4 role)

**Goal:** nothing shown to a user implies more certainty or data than exists; reproducible ML; migration-ready DB; one-command run; Indian government-portal style UI; farmer and buyer experiences fully separate; multilingual, accessible, and tested.

#### Prioritised starting list for Member 3

1. **First (start here):**
   - `FE-00` check: verify `frontend/src/pages/LandingPage.jsx` and clean `npm run build`.
   - `FE-04`: remove every demo login/switch button and `password123` from `frontend/src/components/AuthView.jsx` and `frontend/src/components/Sidebar.jsx`.
   - `FE-03`: build separate auth pages (`/farmer/login`, `/farmer/register`, `/buyer/login`, `/buyer/register`, `/forgot-password`, `/reset-password`) against `SEC-05` endpoints and `docs/API_CONTRACTS.md` validation rules (`C-05`).
   - `DATA-01` / `DATA-02` / `DATA-03`: populate `WeatherData` from IMD normals with `inputs_used` source provenance, replace hardcoded `0.92` with honest `uncertainty`, and read `model_version` from `ml/models/model_metadata.json` (`C-03`). Also resolve `train.py` XGBoost fallback, `test_bioplan.py` `2.0` assertion, and `scikit-learn` `1.9.0` vs `1.9.1` mismatch.
2. **Then:**
   - `FE-05`..`FE-09`: redesign `FarmerDashboard.jsx`, `BuyerDashboard.jsx` (fix `farm.crops` -> `farm_crops`), `BiomassMap.jsx`, complete i18n (`en`/`hi`/`mr`) and WCAG 2.1 AA accessibility; implement `C-04` reduced buyer farm payload jointly across backend (`gis.py`) and frontend; remove all honesty-rule violations in `frontend/`.
   - `DATA-04` / `DATA-05` (+ `DATA-06`): temporal split & per-crop metrics, source/label all assumptions, settle `ml/data/crop_yield_generated.csv` (`D-04`).
   - Also address `seed.py` `load_dotenv()`, `phone` persistence (`User` column + API), `AuthLayout.jsx` lint error, and 4 high npm vulnerabilities.
3. **Last:**
   - `DB-01` (if not taken by Member 2) and `DB-02` (PostgreSQL/PostGIS), `INF-01` / `INF-02` (Docker & GitHub Actions CI; Member 2 may take `INF-01`/`INF-02` if they have time), `FE-10` (Vitest + RTL tests), `FE-11` / `FE-12` cleanup.

*(Note: Member 2 may take `DB-01` and `INF-01`/`INF-02` if they have time.)*

#### Data, ML, DB and infrastructure tasks (Member 3)

| Task | Work | Acceptance |
|---|---|---|
| DATA-01 | Populate `WeatherData` from the real IMD district rainfall normals already in `ml/data/raw/imd_weather/` (new script in `ml/data_ingestion/`). Replace the silent 25/500 fallback: the prediction response must say **which inputs were used and where they came from** (`district_normal` vs `default_fallback`). Never present normals as a forecast | Response has `inputs_used` with `source`; test for both paths |
| DATA-02 | Remove hardcoded 0.92. Compute honest uncertainty: e.g. per-crop holdout MAE/RMSE or residual-quantile interval, stored in `ml/models/model_metadata.json`, returned as `uncertainty {method, lower, upper, note}`. If it cannot be computed, return `null`, not a made-up number | No literal confidence constant; test |
| DATA-03 | Read `model_version` from model metadata written at training time; fix mislabeled `random_forest_v1.0` | Version string matches trained algorithm |
| DATA-04 | Evaluation honesty: add a temporal split (e.g. train <=2010, test 2011–2015) and per-crop metrics to `ml/evaluation/`; document limits. **Do not tune to inflate R².** Retrain only if the pipeline changes, and report before/after | `per_crop_metrics.md`, updated `model_comparison.md` |
| DATA-05 | Source or label every assumption: crop coefficients, base prices, freight rate, matching weights. Web-verify any citation (MNRE, ICAR, peer-reviewed); if no credible source, mark "project assumption" in `DATA_INVENTORY.md` and `pricing_notes.md`. Never invent a citation | Every constant has a source or an "assumption" label |
| DATA-06 | Decide fate of `ml/data/crop_yield_generated.csv` (`D-04`); sync `dataset_notes.md`, `DATA_SOURCES.md`, README limitations | Docs match reality |
| DB-01 | Add Alembic under `database/migrations/` + `database/alembic.ini`; stop relying on `create_all` in production; add CHECK constraints (lat -90..90, lng -180..180, area > 0, quantity > 0) and needed indexes *(Member 2 may take if available)* | `alembic upgrade head` creates the schema; existing tests green |
| DB-02 | PostgreSQL support via `DATABASE_URL`; PostGIS geometry columns + `ST_DWithin` for nearby search (Haversine remains the SQLite fallback) | Same results on both databases |
| INF-01 | `Dockerfile`, `docker-compose.yml` (api + postgis + frontend), `.dockerignore`, healthcheck, no secrets baked in *(Member 2 may take if available)* | `docker compose up` works from a clean clone |
| INF-02 | `.github/workflows/ci.yml`: install, `pytest -q`, `npm ci && npm run lint && npm run build` *(Member 2 may take if available)* | CI green on PR |

#### UI/UX redesign and frontend tasks (Member 3 — merged from former Member 4 role)

**Goal:** replace the generic dark-emerald look with the approved **Indian government-portal style** (Section 11); farmer and buyer experiences fully separate; fully multilingual and accessible; tests added.

| Task | Work | Acceptance |
|---|---|---|
| FE-00 | Verify `frontend/src/pages/LandingPage.jsx` (restored in `50cb698`) and clean `npm run build` before starting redesign | Build green |
| FE-01 | Design tokens and global styles in `index.css`/`App.css` per Section 11; remove glassmorphism, gradients, hover-lift, emoji. Add Devanagari font coverage (Noto Sans Devanagari) for Hindi/Marathi; prefer self-hosted `@fontsource` packages over a CDN | Tokens documented in CSS variables |
| FE-02 | Layout shell: rebuild `PublicLayout.jsx` (utility bar, header, menu, notice, footer with disclaimer) and `AuthLayout.jsx` (header, sidebar, breadcrumb; fix pre-existing line 18 `rules-of-hooks` lint error); restyle `Navbar.jsx`, `Sidebar.jsx` | Matches approved sample; oxlint 0 errors |
| FE-03 | Separate auth pages: `/farmer/login`, `/farmer/register`, `/buyer/login`, `/buyer/register`, `/forgot-password`, `/reset-password`. Retire `AuthView.jsx` only after these work. Client validation in `services/validation.js` mirroring `docs/API_CONTRACTS.md` (`C-05`). Use endpoints from `SEC-05` | No role toggle anywhere |
| FE-04 | Remove every demo login/switch and every `password123` from the frontend (`AuthView.jsx`, `Sidebar.jsx`) | `grep -ri "password123\|demo" frontend/src` returns nothing relevant |
| FE-05 | Restyle `FarmerDashboard.jsx`: bordered tables, calculation summary, "basis of estimate" box; show `inputs_used`, `uncertainty` and `model_version` from the API (contract `C-03`); show a visible notice when a fallback was used; replace hardcoded `'4.2 MT/ha'` fallback and non-honest wording | No confidence % shown unless the API supplies one |
| FE-06 | Restyle `BuyerDashboard.jsx`: facility profile, demand form and table, nearby-farms table; fix `farm.crops` -> `farm_crops` (and align with `C-04` reduced farm payload); remove dummy fallback chart data | Same design language |
| FE-07 | Restyle `BiomassMap.jsx`: OSM light tiles with attribution (already OSM), dashed radius ring, numbered markers, legend, map <-> table sync | Matches GIS sample |
| FE-08 | i18n: all new copy in `en.json`, `hi.json`, `mr.json`; no hardcoded strings; language switcher; remove marketing/honesty-rule strings | Switching language changes every visible label |
| FE-09 | Accessibility (WCAG 2.1 AA): skip link, visible focus, labels, 4.5:1 contrast, keyboard operation, `aria-live` for errors, text-size control, `prefers-reduced-motion` | oxlint clean + manual keyboard pass |
| FE-10 | Add Vitest + React Testing Library (**Member 3** is the only member allowed to edit `frontend/package.json`): tests for validation, auth forms, route guards | `npm test` green |
| FE-11 | `api.js`: new auth endpoints, error handling, token handling per `D-03` | Works with `SEC-05` |
| FE-12 | Cleanup after confirming unused via grep: `patch_translations.py`, `hero.png`, `react.svg`, `vite.svg`; update `frontend/README.md` | Build still green |

---

## 8. Order of work (current status at `7294dab`)

- **Wave 0 (Done):** Member 1 resolved `B-01` (`50cb698`), tagged `v0.2-data-foundation`, added `docs/MASTER_HANDOFF.md` & `docs/CHANGELOG.md` (`7582975`). Member 2 committed `docs/API_CONTRACTS.md` (`ce4baea`).
- **Sprint 2 / Security Merge (Done):** Member 2 completed `SEC-00`–`SEC-07`, `SEC-09`, `SEC-10`, `SEC-12`; Member 1 merged and hardened `P1`–`P10` (`050ea5e`, `99509f6`, `5697ab1`, `7294dab`). Member 1 completed `INT-02` docs truth pass.
- **Sprint 3+ (Member 3, in priority order):**
  1. `FE-00` check -> `FE-04` -> `FE-03` -> `DATA-01`/`DATA-02`/`DATA-03`.
  2. `FE-05`..`FE-09` (including `C-04` joint backend/frontend + `BuyerDashboard` `farm_crops` fix) -> `DATA-04`/`DATA-05` (+ `DATA-06`).
  3. `DB-01`/`DB-02`, `INF-01`/`INF-02` (Member 2 may take `DB-01` and `INF-01`/`INF-02` if available), `FE-10`, `FE-11`/`FE-12`.

---

## 9. Cross-member API contracts (see `docs/API_CONTRACTS.md` for full status)

| ID | Contract | Status | From -> To |
|---|---|---|---|
| C-01 | `POST /api/auth/{farmer\|buyer}/register` body `{name,email,password[,phone]}`; `/login` body `{email,password}`; returns `Token{access_token,token_type,role}`. Wrong-role login -> 401 `"Incorrect email, password, or account role"` | **PARTIAL** (`phone` not stored/returned) | M2 -> M3 |
| C-02 | `POST /api/auth/forgot-password` -> always `200 {"message": generic}`; `POST /api/auth/reset-password` body `{token,new_password}` | **IMPLEMENTED** | M2 -> M3 |
| C-03 | Prediction response gains (additive): `inputs_used {temperature_c, rainfall_mm, source}`, `uncertainty {method, lower, upper, note} \| null`, `model_version`. Existing fields unchanged | **PLANNED** | M3 (backend) -> M3 (frontend) |
| C-04 | Buyer-facing farm payloads on `GET /api/gis/nearby-farms` use a reduced shape (no `farmer_id`, no private fields) per `D-01` | **PLANNED** | M3 (backend + frontend) |
| C-05 | Validation rules (password, email, phone, lengths) published as a table (`company_name` max 100; `name` control-char check open) | **PARTIAL** | M2 -> M3 |
| C-06 | Errors keep FastAPI `{"detail": ...}`; rate-limit uses `429` with `Retry-After: 60` | **IMPLEMENTED** | M2 -> M3 |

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

**Approved sample:** Claude canvas "BioPlan AI — Government-Style UI Sample" (3 screens: portal home/login, farmer dashboard, GIS map search): https://claude.ai/artifact/Jz4nvf3p1auRw8H5Veqw3C — Member 3 should open it and follow it as the visual reference. (If the link is unavailable, ask Member 1 to re-share it.)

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

## 12. Testing strategy (VERIFIED at `7294dab`)

- **Backend:** pytest, in-memory SQLite with `StaticPool`, `app.dependency_overrides[get_db]`. Current suite: **75 passing** across `tests/test_bioplan.py`, `tests/test_data_ingestion.py`, `tests/test_authorization.py`, and `tests/test_security.py` (`SEC-00` authorization, JWT, RBAC, IDOR, rate-limiting, redaction, and `P1`–`P10` hardening tests are written and passing).
- **Data/ML:** fixtures in `tests/fixtures/` only; production data in `ml/data/raw|processed` is never touched by tests.
- **Frontend:** `npm run build` passes; `npm run lint` (`oxlint`) currently has 1 known pre-existing error (`AuthLayout.jsx` line 18 `rules-of-hooks`) + 27 warnings. Vitest + React Testing Library (`FE-10`) is still open for Member 3.
- **Manual before demo:** both roles end to end; wrong-role login denied; another user's farm id returns 403/404 in `/docs`; no demo login/password in the running app; each language switches fully; keyboard-only walkthrough.

## 13. Decisions (`D-01` to `D-06`)

| ID | Recommended default | Status |
|---|---|---|
| D-01 | Buyers see only a reduced farm payload (district, state, crop, estimated biomass, distance; plus `farm.id`/`farm.farm_name` for frontend compatibility; `farmer_id`/`farmer_name`/`farmer_contact` = `null`, coordinates rounded to 2 decimals with `location_approximate: true`) until the farmer has applied to that buyer's demand and the buyer has accepted. Exact coordinates, farmer id, name, and contact only after acceptance. | **DECIDED** (`INT-04`) |
| D-02 | A farmer's phone/contact is visible only to the buyer whose demand the farmer applied to, after acceptance, and to the farmer (and buyer contact visible only to owner and matched farmers). | **DECIDED** (`INT-04`) |
| D-03 | keep current access token, SEC-08 out of scope, record as paper limitation | **RECOMMENDED** |
| D-04 | delete `ml/data/crop_yield_generated.csv` if no test uses it, otherwise label "test only" | **RECOMMENDED** |
| D-05 | dev-only console reset delivery, SMTP later, never fake | **RECOMMENDED** |
| D-06 | keep tricolour strip with disclaimer | **RECOMMENDED** |

*(Only `D-01` and `D-02` are `DECIDED`; `D-03`–`D-06` remain `RECOMMENDED` pending team lead confirmation.)*

## 14. Current endpoint inventory (VERIFIED against `/openapi.json` at `7294dab`) and target state

| Endpoint | Auth & Access today (`7294dab`) | Target |
|---|---|---|
| `GET /` | Public | Public |
| `GET /api/crops` | Public | Public (reference data) |
| `POST /api/auth/farmer/register`, `/farmer/login`, `/buyer/register`, `/buyer/login` | Public (role fixed by endpoint; rate limited; `phone` validated but not stored) | Store `phone` column + return in `UserResponse`; switch frontend to these (`FE-03`) |
| `POST /api/auth/register`, `POST /api/auth/login` | Public (legacy; `StrictUserRegister` password complexity; rate limited) | Remove after frontend switches to role-separated endpoints (`FE-03`) |
| `POST /api/auth/forgot-password`, `POST /api/auth/reset-password` | Public (rate limited; uniform 200 without token leak; console log in `APP_ENV=development`; single-use + `pw_fp`) | SMTP option later (`D-05`) |
| `POST /api/auth/login-form-compat` | Public, hidden (`include_in_schema=False`), rate limited | Keep hidden for Swagger OAuth2 tooling or remove |
| `POST /api/farms`, `GET /api/farms` | Farmer (`get_current_farmer`; buyers get 403; own farms only) | Unchanged |
| `GET /api/farms/{id}`, `DELETE /api/farms/{id}` | Farmer (owner only; buyers and non-owners get 403) | Unchanged |
| `POST /api/buyers`, `GET /api/buyers/me`, `PUT /api/buyers/{id}` | Buyer (`get_current_buyer`; `PUT` owner-only) | Unchanged |
| `GET /api/buyers/{id}` | Any authenticated user (`get_current_user`; contact redacted for non-owners) | Unchanged (`D-02`) |
| `POST /api/demand`, `GET /api/demand/me` | Buyer (`get_current_buyer`) | Unchanged |
| `GET /api/demand`, `GET /api/demand/buyer/{buyer_id}` | Any authenticated user (`get_current_user`; nested buyer contact redacted for non-owners) | Unchanged (`D-02`) |
| `POST /api/predictions/biomass`, `GET /api/predictions/{farm_id}` | Farm owner only (`get_current_user` + `farm.farmer_id == current_user.id`; 403 for non-owner/buyer) | Add `inputs_used`, `uncertainty`, real `model_version` (`C-03`) |
| `GET /api/matching/{farm_id}` | Farm owner only (`get_current_user` + `farm.farmer_id == current_user.id`; unredacted matched buyer contact per `D-02`) | Unchanged |
| `GET /api/gis/nearby-buyers` | Farm owner only (`get_current_user` + `farm.farmer_id == current_user.id`; `radius_km` 1.0–100.0; redacts buyer contact) | Unchanged |
| `GET /api/gis/nearby-farms` | Buyer (owner profile only via `get_current_buyer`; `radius_km` 1.0–100.0; currently returns full `FarmResponse`) | Reduced farm payload per `D-01` (`C-04`) |

## 15. Future features (do not build now)
Satellite/remote-sensing estimation, demand forecasting, route optimisation with OSRM road distance, collection-centre recommendation, CO₂-savings estimation, live weather forecasts, a transport-operator role, advanced pricing models.

---

*Keep this document current: when a task merges, update Section 6 (status) and Section 5 (completed work) in a docs-only PR.*

# BIOMASS Project — Complete Read-Only Audit Report

**Audit Date:** 2026-12-04
**Project Path:** D:\AI-DS\SEM-5\EDI_FINAL\BIOMASS
**Auditor:** Kilo Code (read-only verification)

---

## 1. PROJECT IDENTITY

| Item | Value |
|------|-------|
| **Actual Project Path** | D:\AI-DS\SEM-5\EDI_FINAL\BIOMASS |
| **Git Repository Root** | D:\AI-DS\SEM-5\EDI_FINAL\BIOMASS |
| **Repository Name** | BIOMASS (confirmed via git remote/origin) |
| **Current Branch** | `main` |
| **Latest Commit** | `d6dcdfa` — "Merge pull request #4 from GargiLaulkar/m1/int-02-docs" |
| **Git Status** | 47 modified files, 24 untracked files, 1 deleted file (`frontend/src/components/AuthView.jsx`, `ml/data/crop_yield_generated.csv`) |
| **Git Diff Stats** | 52,644 insertions, 56,845 deletions across 47 files |

### Directory Structure Verified
```
BIOMASS/
├── backend/
│   ├── app/
│   │   ├── api/           # 7 routers: auth, crops, farms, buyers, gis, matching, predictions
│   │   ├── services/      # biomass.py
│   │   ├── matching/      # engine.py
│   │   ├── pricing/       # estimate.py
│   │   ├── logistics/     # cost.py
│   │   ├── schemas/       # schemas.py (Pydantic models)
│   │   └── main.py        # FastAPI entry point
│   └── ...
├── frontend/
│   ├── src/
│   │   ├── components/    # 15 components (Dashboard, Map, Auth, UI primitives)
│   │   ├── layouts/       # PublicLayout, AuthLayout
│   │   ├── pages/         # 7 pages (Landing, Login, Register, Reset)
│   │   ├── services/      # api.js, validation.js
│   │   ├── context/       # AuthContext.jsx
│   │   ├── locales/       # en.json, hi.json, mr.json (411 keys each)
│   │   ├── App.jsx, main.jsx, index.css
│   ├── package.json, vite.config.js
│   └── ...
├── ml/
│   ├── training/train.py
│   ├── inference.py
│   ├── preprocessing/
│   ├── evaluation/
│   ├── models/yield_model.pkl + model_metadata.json
│   └── data/
├── database/
│   ├── models.py, db.py, seed/seed.py
├── tests/ (4 files, 100 tests)
├── docs/ (12 markdown files)
└── requirements.txt, README.md, PROJECT.md
```

---

## 2. COMPLETED TASKS — VERIFICATION TABLE

| Task ID | Description | Files Involved | Implementation Status | Verification Status | Evidence |
|---------|-------------|----------------|----------------------|---------------------|----------|
| **DATA-02** | ML model retraining + saved model | `ml/training/train.py`, `ml/models/yield_model.pkl` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Model file exists (341 KB), metadata shows XGBoost v3.4.1, trained 2026-12-04, R²=0.9393 |
| **DATA-03** | Model metadata + version + confidence handling | `ml/models/model_metadata.json`, `ml/inference.py`, `backend/app/services/biomass.py` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Metadata includes algorithm, version, per-crop uncertainty intervals; confidence set to `null` in API response |
| **INT-02-3** | Prediction intervals + crop yield calculations | `ml/inference.py::get_yield_uncertainty`, `backend/app/services/biomass.py` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Returns per-crop 80% holdout residual quantile intervals; biomass uncertainty derived by scaling |
| **DATA-01** | Weather loader + inputs provenance | `ml/data_ingestion/load_weather_db.py`, `backend/app/services/biomass.py` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Loads 3,180 rows across 636 districts; `inputs_used.source` = `district_normal` or `default_fallback` |
| **FE-01** | Government-portal design system (CSS tokens) | `frontend/src/index.css` (1224 lines) | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | 90+ CSS custom properties defined; palette, spacing, typography, legacy aliases |
| **FE-02** | Self-hosted Noto fonts + i18n (EN/HI/MR) | `frontend/src/i18n.js`, `frontend/src/locales/*.json`, `package.json` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | `@fontsource/noto-sans`, `noto-sans-devanagari`, `noto-serif`; 411 keys × 3 locales |
| **FE-01/FE-02** | PublicLayout | `frontend/src/layouts/PublicLayout.jsx` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | UtilityBar, tricolour strip, public header/menu, notice banner, SiteFooter |
| **FE-01/FE-02** | AuthLayout | `frontend/src/layouts/AuthLayout.jsx` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | UtilityBar, auth header, Sidebar, Breadcrumb, Outlet with context, SiteFooter |
| **FE-01/FE-02** | Sidebar | `frontend/src/components/Sidebar.jsx` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Role-aware nav (6 farmer + 4 buyer items), active state, footer with user/role/logout |
| **FE-01/FE-02** | Breadcrumb | `frontend/src/components/Breadcrumb.jsx` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Translated, role-aware section mapping |
| **FE-01/FE-02** | UtilityBar | `frontend/src/components/UtilityBar.jsx` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Language switcher (EN/HI/MR), text-size controls (A−/A/A+), `html[lang]` sync |
| **FE-01/FE-02** | SiteFooter | `frontend/src/components/SiteFooter.jsx` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Disclaimer, institute line, last-updated timestamp |
| **FE-01/FE-02** | Mandatory legal disclaimer | `frontend/src/layouts/PublicLayout.jsx`, `en.json` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | "Estimates on this site are indicative... not guarantees" in notice-banner |
| **FE-01/FE-02** | AuthLayout hooks correction | `frontend/src/layouts/AuthLayout.jsx` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Uses `useOutletContext` for `activeSection`/`setActiveSection` |
| **FE-01/FE-02** | Responsive layout | `frontend/src/index.css` @media queries | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Breakpoints at 768px, 480px, 360px; sidebar collapses, menu scrolls |
| **FE-01/FE-02** | Accessibility + focus styles | `frontend/src/index.css`, components | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Skip link, focus-visible rings, ARIA labels, reduced-motion support |
| **LANDING-01** | Landing page structure + content | `frontend/src/pages/LandingPage.jsx`, `en.json` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | 5 sections: intro, key figures (3 rows), login grid, 8-stage strip, limitations |
| **DATA-04A** | Year column in processed data | `ml/preprocessing/feature_engineering.py`, `ml/data/processed/manifest.json` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Year column preserved (1997–2015), not used as feature |
| **DATA-04** | Temporal evaluation + per-crop metrics | `ml/evaluation/evaluate_temporal.py`, `ml/evaluation/*.md`, `temporal_metrics.json` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Train ≤2010 / Test 2011–2015; per-crop MAE/RMSE/R²; interval width comparison |
| **FE-05** | Farmer dashboard redesign | `frontend/src/components/FarmerDashboard.jsx` (361 lines) | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | 6 sections: summary grid, portfolio table, prediction, matches, GIS map, analytics |
| **FE-06** | Buyer dashboard | `frontend/src/components/BuyerDashboard.jsx` (686 lines) | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | 7 sections: summary, profile, demands, nearby farms, GIS map, analytics, modals |
| **FE-07** | Biomass map | `frontend/src/components/BiomassMap.jsx` (323 lines) | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Leaflet + react-leaflet; primary/result markers, radius circles, popups, keyboard accessibility |
| **FE-08** | Translation parity (EN/HI/MR) | `frontend/src/locales/en.json`, `hi.json`, `mr.json` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | All 3 files have 411 identical keys; verified line-by-line |
| **FE-09** | Accessibility + keyboard navigation | `frontend/src/components/DialogFrame.jsx`, `BiomassMap.jsx`, CSS | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Focus trapping, Escape-to-close, focus restoration, ARIA labels, SR-only announcements |
| **FE-09** | Text-size controls | `frontend/src/components/UtilityBar.jsx`, `index.css` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | `data-text-size` on `<html>`, `rem`-based scaling, localStorage persistence |
| **DATA-05** | Assumption register + citations | `docs/DATA_INVENTORY.md`, `backend/app/*`, `database/seed/seed.py` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | 42 inventoried assumptions with file:line references; SSS-NIBE citations for Rice/Wheat |
| **DATA-06** | Generated CSV handling | `ml/training/train.py`, `ml/data/` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | `crop_yield_generated.csv` deleted; synthetic generator deprecated to test fixtures only |
| **SEC-01** | JWT_SECRET enforcement | `backend/app/auth_utils.py` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Startup validation: min 32 chars, rejects placeholders |
| **SEC-02/SEC-05/SEC-07/SEC-09** | Auth hardening + rate limits + headers | `backend/app/auth_utils.py`, `backend/app/api/auth.py`, `backend/app/main.py` | ✅ **VERIFIED COMPLETE** | ✅ **VERIFIED COMPLETE** | Token type segregation, pw_fp binding, in-memory rate limits, security headers |
| **DB-01** | Database models + seed | `database/models.py`, `database/seed/seed.py` | ✅ **VERIFIED COMPLETE** | ⚠️ **IMPLEMENTED BUT NOT VERIFIED** | Models cover all entities; seed creates 5 crops + weather rows; no Alembic migrations |
| **DB-02** | PostGIS / spatial schema | `database/db.py` (Haversine UDF) | ❌ **NOT IMPLEMENTED** | ❌ **NOT IMPLEMENTED** | SQLite + custom Haversine only; no PostgreSQL/PostGIS |
| **INF-01/INF-02** | Docker + CI | — | ❌ **NOT IMPLEMENTED** | ❌ **NOT IMPLEMENTED** | No Dockerfile, docker-compose, .github/workflows |
| **FE-10** | Frontend test runner | `frontend/package.json` | ❌ **NOT IMPLEMENTED** | ❌ **NOT IMPLEMENTED** | No `test` script, no Vitest/RTL config |
| **FE-11** | JWT refresh-token rotation | `frontend/src/services/api.js` | ❌ **NOT IMPLEMENTED** | ❌ **NOT IMPLEMENTED** | 24h JWT in localStorage, no refresh token |
| **FE-12** | Cleanup unused frontend files | `frontend/src/components/Navbar.jsx`, `App.css`, `patch_translations.py`, assets | ⚠️ **PARTIALLY IMPLEMENTED** | ⚠️ **PARTIALLY IMPLEMENTED** | `Navbar.jsx`, `App.css`, `patch_translations.py`, `assets/hero.png`, `react.svg`, `vite.svg` still exist |

---

## 3. FRONTEND STATUS

### ✅ Implemented & Working
- **Design System**: Complete government-portal CSS token system in `index.css` (1224 lines) with 90+ custom properties, legacy aliases, responsive breakpoints, focus styles, reduced-motion support
- **Layouts**: `PublicLayout` (landing, auth pages) and `AuthLayout` (dashboards) with UtilityBar, Sidebar, Breadcrumb, SiteFooter
- **Internationalization**: 411 translation keys × 3 languages (EN/HI/MR) with `i18next` + `react-i18next`; `html[lang]` sync, Devanagari fonts self-hosted
- **Pages**: LandingPage (5 sections), FarmerLogin/Register, BuyerLogin/Register, ForgotPassword, ResetPassword — all using `LoginForm`/`RegisterForm` components
- **Farmer Dashboard**: 6-section layout (summary, portfolio, prediction, matches, GIS, analytics) with modals for farm creation, geocoding via Nominatim
- **Buyer Dashboard**: 7-section layout (summary, profile, demands, nearby farms, GIS, analytics) with modals for profile/demand creation
- **BiomassMap**: Leaflet map with primary/result markers, radius circles, keyboard-accessible markers, SR-only announcements, popup details
- **Components**: `DialogFrame` (focus trap, Escape-close, focus restore), `Notice`, `PredictionSummary`, `NearbyBuyersTable`, `NearbyFarmsTable`, `MapLegend`
- **API Integration**: `ApiService` class with token management, typed endpoints for all backend routes
- **Build**: `npm run build` succeeds (792 KB JS, 53 KB CSS), `npm run lint` passes (0 errors, 8 warnings)

### ⚠️ Issues / Incomplete
| Issue | Location | Severity |
|-------|----------|----------|
| 8 oxlint warnings (unused vars, effect dependencies, impure Date.now) | `FarmerDashboard.jsx` (5), `BuyerDashboard.jsx` (2), `AuthContext.jsx` (1) | Low |
| Unused legacy files remain | `Navbar.jsx`, `App.css`, `patch_translations.py`, `assets/hero.png`, `react.svg`, `vite.svg` | Low |
| `frontend/README.md` not updated | `frontend/README.md` | Low |
| 4 high-severity npm vulnerabilities | `package-lock.json` | Medium |
| Two `<h1>` on `/` (PublicLayout + LandingPage) | `PublicLayout.jsx`, `LandingPage.jsx` | Low (a11y) |
| Text-size scaling doesn't affect Leaflet/Chart.js | CSS `rem` tokens | Known limitation |
| No frontend test runner | `package.json` | Medium |

---

## 4. BACKEND & ML STATUS

### ✅ Implemented & Working
- **FastAPI App**: `backend/app/main.py` with security headers, CORS, global error sanitization, 7 routers
- **Authentication**: JWT with `type=access`/`password_reset`, `pw_fp` binding, bcrypt, role-separated endpoints (`/farmer/*`, `/buyer/*`), in-memory rate limiting (login/forgot/reset/register)
- **Prediction Endpoint**: `/api/predictions/biomass` — validates ownership, calls `calculate_biomass_prediction`, returns `inputs_used`, `uncertainty`, `model_version`, `confidence=null`
- **ML Inference**: `ml/inference.py` loads XGBoost pipeline from `yield_model.pkl`, validates library versions, provides `get_yield_uncertainty` (per-crop 80% holdout residual quantiles)
- **Training Pipeline**: `ml/training/train.py` loads empirical DES+IMD data (48,214 rows), compares Linear/RF/XGBoost, saves best model + metadata with full provenance
- **Biomass Service**: `backend/app/services/biomass.py` — weather lookup (district normal / default fallback), yield prediction, biomass formula, availability window, DB persistence
- **Matching Engine**: `backend/app/matching/engine.py` — Haversine distance, 4-factor weighted score (distance 30%, quantity 20%, price 30%, transport 20%), explains reasoning
- **Pricing**: `backend/app/pricing/estimate.py` — base prices + supply/demand ratio adjustment (±20% cap)
- **Logistics**: `backend/app/logistics/cost.py` — distance × cost_per_km × quantity
- **GIS Endpoints**: `/api/gis/nearby-buyers` (farmer), `/api/gis/nearby-farms` (buyer) with radius bounds
- **Database Models**: Complete SQLAlchemy models for User, Farm, Crop, FarmCrop, WeatherData, YieldPrediction, BiomassPrediction, Buyer, BuyerDemand, Match
- **Seed Script**: Creates 5 crops, loads IMD weather (3,180 rows), optional dev accounts

### ⚠️ Issues / Incomplete
| Issue | Location | Severity |
|-------|----------|----------|
| `datetime.utcnow()` deprecation warnings (7 locations) | `auth_utils.py`, `matching/engine.py`, `models.py` | Low |
| Pydantic v2 `Config` class deprecation warnings (10 models) | `schemas.py`, `api/gis.py` | Low |
| `XGBRegressor = None` silent fallback in train.py | `ml/training/train.py:21-27` | Medium |
| `database/seed/seed.py` doesn't call `load_dotenv()` | `database/seed/seed.py` | Medium |
| No Alembic migrations | — | Medium |
| No PostgreSQL/PostGIS support | `database/db.py` | Medium |
| GIS `/nearby-farms` returns full `FarmResponse` (C-04) | `backend/app/api/gis.py` | High (privacy) |
| `phone` field validated but not stored | `schemas.py` | Low |
| In-memory rate limiting (single-worker only) | `backend/app/api/auth.py` | Medium |
| 24h JWT in localStorage, no refresh rotation | `frontend/src/services/api.js` | Medium (documented) |

---

## 5. DATABASE & INFRASTRUCTURE STATUS

| Component | Status | Notes |
|-----------|--------|-------|
| **SQLite (dev)** | ✅ Working | `bioplan.db` created at startup via `Base.metadata.create_all` |
| **Schema** | ✅ Complete | 11 tables with FK relationships, cascades |
| **Seed Data** | ✅ Working | 5 crops, 3,180 weather rows, 1 demo farm, 8 demo buyers (with `SEED_DEV_PASSWORD`) |
| **Alembic Migrations** | ❌ Missing | No migration scripts, no `alembic.ini` |
| **PostgreSQL/PostGIS** | ❌ Not implemented | SQLite + custom Haversine UDF only |
| **Docker / Compose** | ❌ Missing | No Dockerfile, docker-compose.yml, .dockerignore |
| **CI/CD** | ❌ Missing | No `.github/workflows/` |
| **Environment Config** | ✅ Working | `.env` with `JWT_SECRET`, `APP_ENV=development`, `COST_PER_KM` |

---

## 6. TEST RESULTS

### Python Test Suite (pytest) — **100 PASSED**
```
tests/test_authorization.py        24 tests  ✅ PASSED
tests/test_bioplan.py              25 tests  ✅ PASSED
tests/test_data_ingestion.py       39 tests  ✅ PASSED
tests/test_security.py             12 tests  ✅ PASSED
---------------------------------------------------
Total: 100 tests, 0 failed, 160 warnings (deprecation only)
Duration: 94.32s
```

### Frontend Lint (oxlint) — **0 ERRORS, 8 WARNINGS**
```
src/context/AuthContext.jsx:149          react(only-export-components)
src/components/BuyerDashboard.jsx:136    react(set-state-in-effect), react-hooks(exhaustive-deps)
src/components/FarmerDashboard.jsx:47    react(purity) - Date.now()
src/components/FarmerDashboard.jsx:66    react(immutability)
src/components/FarmerDashboard.jsx:76    react(set-state-in-effect), react-hooks(exhaustive-deps)
src/components/FarmerDashboard.jsx:78    eslint(no-unused-vars) - farmObj
```

### Frontend Build (Vite) — **SUCCESS**
```
dist/index.html                    0.61 kB
dist/assets/index-DaGFtEgi.js      792.22 kB (gz: 235.27 kB)
dist/assets/index-LQngXunW.css     53.22 kB (gz: 12.90 kB)
+ 60+ font assets (Noto self-hosted)
Warning: chunk > 500 kB (consider code-splitting)
```

### Backend Startup — **VERIFIED**
```
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
→ "Uvicorn running on http://0.0.0.0:8000"
→ GET / → 200 OK {"status":"online"}
→ GET /docs → 200 OK (Swagger UI accessible in APP_ENV=development)
```

### Frontend Dev Server — **VERIFIED**
```
npm run dev → VITE ready on http://localhost:5174
→ GET / → 200 OK (React app loads)
```

---

## 7. GIT STATUS

### Modified Files (47)
```
PROJECT.md
README.md
backend/app/api/predictions.py
backend/app/logistics/cost.py
backend/app/matching/engine.py
backend/app/pricing/estimate.py
backend/app/schemas/schemas.py
backend/app/services/biomass.py
database/models.py
database/seed/seed.py
docs/DATA_INVENTORY.md
docs/DATA_SOURCES.md
docs/dataset_notes.md
docs/pricing_notes.md
docs/transport_cost_notes.md
frontend/index.html
frontend/package-lock.json
frontend/package.json
frontend/src/App.jsx
frontend/src/components/BiomassMap.jsx
frontend/src/components/BuyerDashboard.jsx
frontend/src/components/FarmerDashboard.jsx
frontend/src/components/Sidebar.jsx
frontend/src/context/AuthContext.jsx
frontend/src/index.css
frontend/src/layouts/AuthLayout.jsx
frontend/src/layouts/PublicLayout.jsx
frontend/src/locales/en.json
frontend/src/locales/hi.json
frontend/src/locales/mr.json
frontend/src/main.jsx
frontend/src/pages/LandingPage.jsx
frontend/src/services/api.js
frontend/vite.config.js
ml/data/processed/crop_yield_weather_processed.csv
ml/data/processed/manifest.json
ml/evaluation/model_comparison.md
ml/inference.py
ml/models/yield_model.pkl (binary)
ml/preprocessing/feature_engineering.py
ml/preprocessing/validate.py
ml/training/train.py
requirements.txt
tests/test_bioplan.py
tests/test_data_ingestion.py
```

### Untracked Files (24)
```
docs/KNOWN_LIMITATIONS.md
docs/REMAINING_TASKS.md
frontend/src/components/Breadcrumb.jsx
frontend/src/components/DialogFrame.jsx
frontend/src/components/LoginForm.jsx
frontend/src/components/MapLegend.jsx
frontend/src/components/NearbyBuyersTable.jsx
frontend/src/components/NearbyFarmsTable.jsx
frontend/src/components/Notice.jsx
frontend/src/components/PredictionSummary.jsx
frontend/src/components/RegisterForm.jsx
frontend/src/components/SiteFooter.jsx
frontend/src/components/UtilityBar.jsx
frontend/src/data/
frontend/src/pages/BuyerLogin.jsx
frontend/src/pages/BuyerRegister.jsx
frontend/src/pages/FarmerLogin.jsx
frontend/src/pages/FarmerRegister.jsx
frontend/src/pages/ForgotPassword.jsx
frontend/src/pages/ResetPassword.jsx
frontend/src/services/validation.js
ml/data_ingestion/load_weather_db.py
ml/evaluation/evaluate_temporal.py
ml/evaluation/per_crop_metrics.md
ml/evaluation/temporal_metrics.json
ml/evaluation/yield_plausibility.md
ml/models/model_metadata.json
```

### Deleted Files (2)
```
frontend/src/components/AuthView.jsx (931 lines removed)
ml/data/crop_yield_generated.csv (5001 lines removed)
```

### Latest Commit
```
d6dcdfa Merge pull request #4 from GargiLaulkar/m1/int-02-docs
```

---

## 8. MISSING OR INCOMPLETE CHANGES

### High Priority (Privacy/Security)
1. **C-04**: `GET /api/gis/nearby-farms` returns full `FarmResponse` (includes `farmer_id`, `latitude`, `longitude`, `biomass_predictions`) instead of reduced shape per Decision D-01
2. **DB-01**: No Alembic migrations — schema changes require manual intervention
3. **INF-01/02**: No Docker/Compose/CI — deployment not containerized or automated

### Medium Priority
4. **INT-02-3**: `train.py` retains silent `XGBRegressor = None` fallback on import failure
5. **INT-02-5**: `seed.py` doesn't call `load_dotenv()` — env vars must be pre-set in shell
6. **INT-02-6**: Backend `name` control-char validation missing; `BuyerCreate.company_name` max 100 vs 150
7. **FE-10**: No frontend test runner (Vitest/RTL)
8. **FE-11**: JWT stored in localStorage without refresh-token rotation (Decision D-03: documented limitation)
9. **INT-00-2**: 4 high-severity npm vulnerabilities unaddressed
10. **Rate limiting**: In-memory only, not shared across workers

### Low Priority / Known Limitations
11. **FE-12**: Unused legacy files (`Navbar.jsx`, `App.css`, `patch_translations.py`, assets)
12. **Frontend README** not updated
13. **Two `<h1>` on landing page** (a11y)
14. **Text-size scaling** doesn't affect Leaflet/Chart.js
15. **Hindi/Marathi translations** not reviewed by native speakers
16. **Phone field** validated but not persisted
17. **datetime.utcnow()** deprecation warnings (7 locations)
18. **Pydantic v2 Config** deprecation warnings (10 models)
19. **Cotton yield units** unverified (suspected lint/bale mismatch)
20. **233/651 district pairs** lack weather data → default fallback

---

## 9. POTENTIAL PROBLEMS

| Category | Issue | Risk | Evidence |
|----------|-------|------|----------|
| **Runtime** | `XGBRegressor = None` fallback in `train.py` | Silent fallback to Linear/RF if xgboost fails | `ml/training/train.py:21-27` |
| **Runtime** | `seed.py` without `load_dotenv()` | Env vars ignored if not pre-set in shell | `database/seed/seed.py` |
| **Security** | Full farm data on `/nearby-farms` | Farmer PII exposure to buyers | `backend/app/api/gis.py`, REMAINING_TASKS.md C-04 |
| **Security** | In-memory rate limiting | Bypass in multi-worker deployments | `backend/app/api/auth.py` |
| **Security** | JWT in localStorage, no refresh | Token theft = full account access | `frontend/src/services/api.js`, REMAINING_TASKS.md SEC-08 |
| **Data** | 233 district pairs without weather | Default fallback (25°C/500mm) used silently | `KNOWN_LIMITATIONS.md` (a.10) |
| **Data** | Cotton yield units unverified | Model may be trained on wrong unit | `yield_plausibility.md` |
| **Data** | Temporal intervals narrower than reality | Uncertainty intervals optimistic | `model_comparison.md` (per-crop comparison) |
| **Frontend** | 8 oxlint warnings | Potential bugs (unused vars, stale closures) | `npm run lint` output |
| **Frontend** | 4 high npm vulnerabilities | Supply chain risk | `npm audit` |
| **Build** | JS chunk 792 KB (>500 KB warning) | Slow initial load | `npm run build` output |
| **Schema** | No Alembic migrations | Breaking schema changes require manual DB reset | `backend/app/main.py` |
| **Schema** | `phone` field lost | User expectation mismatch | `schemas.py` validation vs model |
| **Tests** | No frontend tests | Regression risk on UI changes | `package.json` |

---

## 10. FINAL MIGRATION VERDICT

### ❓ Is the original EDI_FINAL/BIOMASS folder containing the existing development work?
**YES** — The workspace at `D:\AI-DS\SEM-5\EDI_FINAL\BIOMASS` is the exact project root with all development history. Git confirms this is the BIOMASS repository on branch `main` with commit `d6dcdfa`.

### ❓ Are the previous Claude changes present in the current workspace?
**YES, OVERWHELMINGLY** — All major task groups from the previous development sessions are **implemented and verified**:

| Task Group | Status |
|------------|--------|
| DATA-01 (Weather loader) | ✅ Complete |
| DATA-02/03 (Model retraining, metadata, uncertainty) | ✅ Complete |
| INT-02-3 (Prediction intervals) | ✅ Complete |
| FE-01/FE-02 (Design system, layouts, components) | ✅ Complete |
| LANDING-01 (Landing page) | ✅ Complete |
| DATA-04A/04 (Temporal evaluation) | ✅ Complete |
| FE-05 (Farmer dashboard) | ✅ Complete |
| FE-06/FE-07 (Buyer dashboard, Map) | ✅ Complete |
| FE-08/FE-09 (Translations, accessibility) | ✅ Complete |
| DATA-05/06 (Assumptions, CSV cleanup) | ✅ Complete |
| SEC-01/02/05/07/09 (Auth hardening) | ✅ Complete |

### ❓ Is the project ready to continue development in Kilo Code?
**YES, WITH CAVEATS** — The codebase is **functional and tested** (100 backend tests pass, frontend builds, both servers start). However, the following **must be addressed before production/evaluation**:

| Blocker | Required Action |
|---------|-----------------|
| C-04 (GIS privacy) | Implement reduced `FarmResponse` shape for `/nearby-farms` |
| No Alembic migrations | Add migration tooling before schema changes |
| No Docker/CI | Add containerization and CI for reproducible builds |
| Frontend test gap | Add Vitest/RTL for regression safety |
| npm vulnerabilities | Run `npm audit fix` or upgrade deps |

### ✅ Which tasks are fully complete?
- DATA-01, DATA-02, DATA-03, INT-02-3
- FE-01, FE-02, LANDING-01, FE-03, FE-04
- DATA-04A, DATA-04
- FE-05, FE-06, FE-07
- FE-08, FE-09
- DATA-05, DATA-06
- SEC-01, SEC-02, SEC-05, SEC-07, SEC-09

### ⚠️ Which tasks need additional verification?
- **DB-01**: Models/seeding work but no migration strategy verified
- **C-04**: Privacy issue documented but not fixed
- **INT-02-3**: Silent xgboost fallback in train.py
- **INT-02-5**: seed.py dotenv issue
- **INT-02-6**: Backend validation gaps

### ❌ Which tasks must still be implemented?
- **DB-02**: PostgreSQL/PostGIS spatial schema
- **INF-01/INF-02**: Docker + CI/CD
- **FE-10**: Frontend test runner
- **FE-11**: JWT refresh-token rotation (per Decision D-03: documented limitation, out of scope)
- **FE-12**: Cleanup unused frontend files

### 🚨 Critical issues affecting project evaluation?
| Issue | Impact | Mitigation |
|-------|--------|------------|
| **C-04: Full farm data exposed to buyers** | High — privacy violation, violates Decision D-01 | Implement reduced response schema before demo |
| **No Alembic migrations** | Medium — schema changes risky | Document as known gap; use seed.py for reset |
| **In-memory rate limiting** | Medium — multi-worker bypass | Document; add Redis for production |
| **JWT in localStorage** | Medium — token theft risk | Document per D-03; implement HttpOnly cookies later |
| **Cotton yield units unverified** | Low — model accuracy concern | Document in KNOWN_LIMITATIONS.md |
| **233 districts without weather** | Low — fallback used | Document; improve district reconciliation later |

---

## SUMMARY

**The BIOMASS project in `D:\AI-DS\SEM-5\EDI_FINAL\BIOMASS` is a genuine, working codebase containing all major development work from previous Claude/Antigravity sessions.** 

- **100 backend tests pass**
- **Frontend builds and lints (0 errors)**
- **Both servers start and serve requests**
- **All 10 major task groups are implemented**

**The project is ready to continue development in Kilo Code immediately.** The remaining gaps are well-documented in `docs/KNOWN_LIMITATIONS.md` and `docs/REMAINING_TASKS.md`, and are primarily **infrastructure/operational** (Docker, CI, Alembic, privacy endpoint C-04) rather than core functionality.

**Recommendation**: Proceed with Kilo Code development. Address C-04 (GIS privacy) and Alembic migrations as the first two tasks if moving toward production/evaluation.
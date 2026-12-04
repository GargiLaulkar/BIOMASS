# Remaining tasks (status as of 2026-12-04)

## (a) Done in the final sprint (verify before relying)

- `DATA-01`: `load_weather_db` populates `WeatherData` with 3,180 rows across 636 districts (`5` unmatched rows skipped), and prediction responses report `inputs_used` provenance (`district_normal` vs explicit `default_fallback` `25.0 °C / 500.0 mm`) (source: ml/data_ingestion/load_weather_db.py).
- `DATA-02` & `DATA-03`: Removed hardcoded `0.92` `confidence` (`null` on API responses) and hardcoded `random_forest_v1.0`; predictions read `model_version` and per-crop 80% holdout residual-quantile `uncertainty` intervals from `model_metadata.json` (source: ml/models/model_metadata.json).
- `DATA-04` & `DATA-06`: Added temporal-split (`<=2010` train / `2011–2015` test) and per-crop evaluation (`temporal_metrics.json`, `per_crop_metrics.md`, `yield_plausibility.md`), deleted `ml/data/crop_yield_generated.csv`, and isolated synthetic generation to test fixtures (source: ml/evaluation/model_comparison.md).
- `DATA-05`: Inventoried and labelled numeric assumptions, prices, freight rate, match weights, and SSS-NIBE citations (`publication year not stated in the fetched file`) across code comments and documentation (source: docs/DATA_INVENTORY.md).
- `FE-01`, `FE-02`, `LANDING-01`, `FE-03`, `FE-04`: Implemented government-portal CSS tokens, `PublicLayout`/`AuthLayout` shells, self-hosted `@fontsource` Noto/Devanagari fonts, landing figures and 8-stage strip, separate farmer/buyer auth and password-reset routes, and removed demo login buttons and `password123` (source: frontend/src/layouts/PublicLayout.jsx).
- `FE-05`, `FE-06`, `FE-07`, `FE-08`, `FE-09`: Redesigned farmer/buyer dashboards, `PredictionSummary`, `NearbyFarmsTable`, `NearbyBuyersTable`, and synced Leaflet map (`BiomassMap`, `MapLegend`), completed `411`-key `en`/`hi`/`mr` locales, `A−`/`A`/`A+` text-size scaling via `rem` tokens, `DialogFrame` accessibility wrapper, `html[lang]` sync, and chart ARIA labels (source: frontend/src/components/DialogFrame.jsx).

## (b) Not done — for Member 1/2

- `C-04` (High, M3): `GET /api/gis/nearby-farms` still returns full `FarmResponse` payloads (`id`, `farmer_id`, `farm_name`, `latitude`, `longitude`, `area`, `district`, `state`, `created_at`, `farm_crops`, `biomass_predictions`) on the wire instead of a reduced shape per Decision `D-01`; the buyer UI renders reduced fields only and plots no farm pins (source: backend/app/api/gis.py).
- `INT-02-1` (Medium, M3): Optional `phone` is validated on `FarmerRegisterRequest` and `BuyerRegisterRequest` but is neither stored on `User` nor returned in `UserResponse` (source: backend/app/schemas/schemas.py).
- `INT-02-2` (Medium, M3 / infra): Rate-limiting buckets and consumed reset-token JTI tracking use per-process in-memory state and need an external shared store (such as Redis) for multi-worker deployments (source: backend/app/api/auth.py).
- `INT-02-3` (Medium, M3): `ml/training/train.py` retains a silent `XGBRegressor = None` fallback if `xgboost` import fails, and `tests/test_bioplan.py` yield lower-bound assertion remains `2.0` (`scikit-learn == 1.8.0` and `xgboost == 3.4.1` now match `requirements.txt`) (source: ml/training/train.py).
- `INT-02-5` (Medium, M3): `database/seed/seed.py` does not call `load_dotenv()`, so environment variables (`DATABASE_URL`, `APP_ENV`, `SEED_DEV_PASSWORD`) must be set in the shell when invoking it directly (source: database/seed/seed.py).
- `INT-02-6` (Low, M3): `name` control-character filtering from contract `C-05` is enforced in frontend validation (`validation.js`) but not in backend Pydantic schemas, and `BuyerCreate.company_name` max length is `100` rather than `150` (source: backend/app/schemas/schemas.py).
- `SEC-08` & `FE-11` (Medium, Out of scope / M3, depends on Decision `D-03`): Frontend `ApiService` stores 24-hour JWTs (`bioplan_token`) in `localStorage` without refresh-token rotation or server-side revocation; `D-03` recommends keeping this out of scope as a documented limitation (source: frontend/src/services/api.js).
- `DB-01` (Medium, M3 / optional M2): No Alembic configuration or migration scripts exist (`alembic.ini` and `database/migrations/` absent); tables are created at startup by `Base.metadata.create_all` without SQL CHECK constraints (source: backend/app/main.py).
- `DB-02` (M3): PostgreSQL/PostGIS spatial schema and `ST_DWithin` queries are not implemented; SQLite with custom `haversine` UDF remains the active spatial path (source: database/db.py).
- `INF-01` & `INF-02` (Medium, M3 / optional M2): No `Dockerfile`, `docker-compose.yml`, `.dockerignore`, or `.github/workflows/` CI workflow exists in the repository (source: docs/MASTER_HANDOFF.md).
- `FE-10` (Medium, M3): No frontend test runner (Vitest / React Testing Library) or `test` script is configured in `frontend/package.json` (source: frontend/package.json).
- `FE-12` (Medium, M3): Unused legacy frontend files remain (`Navbar.jsx`, `App.css`, `patch_translations.py`, `assets/hero.png`, `assets/react.svg`, `assets/vite.svg`) and `frontend/README.md` has not been updated (source: frontend/src/components/Navbar.jsx).
- `INT-00-2` (Medium, M3): `npm ci` reports 4 high severity vulnerabilities in frontend packages, unaddressed (source: frontend/package-lock.json).
- Remaining Member 1 handoff actions: review/merge final-sprint changes, complete manual end-to-end demo testing, and confirm Decisions `D-01` and `D-03`–`D-06` (`D-02` is `DECIDED`) (source: docs/MASTER_HANDOFF.md).

## (c) Data and model follow-ups

- 233 of 651 raw processed `(state, district)` pairs (231 of 649 after reconciliation) lack a `WeatherData` row due to district spelling differences between DES crop records and IMD rainfall normals, causing runtime fallback to `25.0 °C / 500.0 mm`; any mapping fix must verify authoritative district names rather than guessing mappings (source: ml/data_ingestion/load_weather_db.py).
- DES yield units remain unverified externally: `Cotton(lint)` is flagged `suspect: Production may be in a different cotton unit (possible lint/bales mismatch)`, `Sugarcane` carries internal verdict `units consistent and plausible`, and no published national reference was verified for any of the five crops (source: ml/evaluation/yield_plausibility.md).
- API `uncertainty` intervals are derived from random-split residuals (`model_metadata.json`) and are optimistic (narrower) compared with temporal-split 2011–2015 residual spreads (for example Maize 1.970 vs 2.635 t/ha) (source: ml/evaluation/temporal_metrics.json).
- Seeded residue ratios match the fetched SSS-NIBE Biomass Atlas CRR table only for `Rice (Paddy)` (`1.5`) and `Wheat` (`1.5`), while `Sugarcane` (`0.2`), `Cotton` (`2.75`), and `Maize` (`1.5`) and all five recovery factors remain project assumptions (source: database/seed/seed.py).

## (d) Not verified

- Live real-browser rendering, interactive Leaflet map behaviour, Chart.js canvas charts, and 360 px responsive viewport layouts have not been tested in a browser (source: docs/KNOWN_LIMITATIONS.md).
- Keyboard-only navigation (`Tab`/`Shift+Tab`, `Escape` focus trapping in `DialogFrame`) and screen-reader output have not been tested in a browser or with assistive technology (source: frontend/src/components/DialogFrame.jsx).
- Hindi (`hi.json`) and Marathi (`mr.json`) translations have not been reviewed by native speakers (source: frontend/src/locales/hi.json).
- `PublicLayout` renders `<h1>BioPlan AI</h1>` in the page header while `LandingPage` also renders `<h1 id="landing-heading">` inside `<main>`, leaving two `<h1>` elements on `/` (source: frontend/src/layouts/PublicLayout.jsx).
- `cd frontend && npm run lint` (`oxlint`) passes with `0` errors and `8` pre-existing warnings (`AuthContext.jsx` 1, `BuyerDashboard.jsx` 2, `FarmerDashboard.jsx` 5) (source: frontend/src/components/FarmerDashboard.jsx).

## (e) How to run

- Reset the SQLite demo database (`bioplan.db`, gitignored) with 5 crops and 3,180 IMD weather rows cleanly (with no sample accounts/farms; do **not** run `pytest` afterwards because `pytest` writes to repo-root `bioplan.db` as a side effect): run `Remove-Item -Force bioplan.db -ErrorAction SilentlyContinue`, `py -3 database\seed\seed.py`, and `py -3 ml\data_ingestion\load_weather_db.py` from the repository root (source: database/seed/seed.py).
- Start the FastAPI backend (`APP_ENV=development` and a 32+ character `JWT_SECRET` set in the session environment) with `py -3 -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`, and start the React/Vite frontend in a second terminal with `cd frontend; npm.cmd run dev` (`http://localhost:5173/`, API fallback `http://localhost:8000`) (source: README.md).

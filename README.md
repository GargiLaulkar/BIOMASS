# BioPlan AI

## About

BioPlan AI is a full-stack platform designed to connect farmers generating agricultural residue with industrial buyers. It combines an ML-based crop yield prediction model with deterministic biomass, transport-cost, indicative pricing, and geospatial buyer-matching formulas to help farmers evaluate residue supply options and buyers locate nearby agricultural feedstock.

The application combines a React dashboard, a FastAPI backend, Leaflet GIS proximity search (Haversine distance), a per-crop `scikit-learn` Random Forest yield-regression pipeline (`PerCropRandomForestRegressor`) trained on historical Indian agricultural and meteorological normal data, live Open-Meteo weather lookup, and an optional server-side Gemini agricultural assistant.

> **Note:** This repository is a prototype and decision-support tool, not a production procurement, pricing, or agronomic advisory system. See [Known limitations](#known-limitations) before relying on its estimates.

## What it does

- Supports separate **farmer** and **buyer** portals and endpoints using JWT authentication with token-type segregation (`access` vs. `password_reset`) and password-hash fingerprint invalidation.
- Lets farmers create farms with live browser geolocation or manual coordinates, crop, area, season, and expected harvest date, and update farm coordinates via `PATCH /api/farms/{id}/location`.
- Fetches live Open-Meteo weather (`temperature_2m`, `precipitation`) for farm coordinates with explicit fallback to IMD district normals and safe defaults, predicts crop yield, and derives recoverable biomass with scientific residue/recovery factors and 80% uncertainty intervals.
- Shows farms and facilities on Leaflet maps and finds nearby counterparties with a Haversine-distance query (`1–100 km`).
- Lets buyers maintain a facility profile, publish biomass quantity/date-window/offered-price demands, manage incoming farmer applications, and confirm procurement pickup slots.
- Ranks matching buyers by distance, demand coverage, offer price, and transport cost, while allowing farmers to browse open procurement demands and apply or book pickup slots.
- Provides an authenticated server-side Gemini chat assistant (`POST /api/chat`) for general agricultural and platform guidance.
- Includes reproducible data-cleaning, feature-engineering, model-training, temporal evaluation, and automated-test suites.

## Architecture

```text
React 19 + Vite frontend (port 5173)
        │ JWT / JSON HTTP
        ▼
FastAPI backend (port 8000)
        ├── SQLAlchemy → SQLite by default (bioplan.db)
        ├── ML inference → serialized PerCropRandomForestRegressor (yield_model.pkl)
        ├── Open-Meteo live weather → IMD WeatherData fallback
        ├── biomass / pricing / matching / procurement services
        ├── Haversine GIS queries
        └── Server-side Gemini chat service (/api/chat)

DES crop-production data + IMD rainfall normals
        ▼
cleaning and feature engineering
        ▼
processed training CSV → model evaluation → yield_model.pkl
```

## Repository layout

| Path | Purpose |
| --- | --- |
| `frontend/` | Vite/React single-page UI, dashboards, Leaflet map, Chart.js visualizations, and browser-side auth state. |
| `backend/app/` | FastAPI entry point, API routers, authentication, schemas, matching, pricing, logistics, and biomass services. |
| `database/` | SQLAlchemy engine/models and an idempotent development seed script. |
| `ml/` | Data ingestion, validation/cleaning, feature engineering, training, inference, trained model, and evaluation report. |
| `ml/data/raw/` | Versioned DES crop production and IMD rainfall source files. |
| `ml/data/processed/` | Model-ready 48,214-row processed dataset and manifest. |
| `docs/` | Data provenance/inventory and pricing/transport assumptions. |
| `tests/` | API, service, GIS, ML-inference, data-pipeline, and formula tests. |

## Quick start

Prerequisites: Python 3.10+ and Node.js 20+ are recommended.

1. Create and activate a Python virtual environment from the repository root, then install Python dependencies.

   **Linux / macOS (bash):**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

   **Windows (PowerShell):**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Create your local `.env` configuration and set a valid `JWT_SECRET` (at least 32 characters; startup fails if left unset or set to the `.env.example` placeholder). Set `APP_ENV=development` in `.env` for local development (enables dev console reset-token logging and allows Swagger `/docs` assets without strict CSP).

   **Linux / macOS (bash):**
   ```bash
   cp .env.example .env
   python3 -c "import secrets; print(secrets.token_hex(32))"
   ```

   **Windows (PowerShell):**
   ```powershell
   Copy-Item .env.example .env
   .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
   ```

   Open `.env` and set:
   - `JWT_SECRET=<paste-generated-64-char-hex-key>`
   - `APP_ENV=development`

   Before exposing the API outside local development, generate a fresh `JWT_SECRET`, set `APP_ENV=production`, restrict `CORS_ALLOWED_ORIGINS`, and use a managed database.

3. Seed the 5 crop catalogue rows into the database (and load IMD district rainfall normals with `py -3 ml/data_ingestion/load_weather_db.py`). User accounts are created through the registration pages (`/farmer/register` and `/buyer/register`); no default demo accounts or pre-seeded farms are created for normal startup.

   > **Note:** `database/seed/seed.py` does **not** call `load_dotenv()`. Running `seed.py` without `SEED_DEV_PASSWORD` seeds only the 5 crops (`Rice (Paddy)`, `Wheat`, `Sugarcane`, `Cotton`, `Maize`) and skips sample user accounts, farms, and buyers. Sample development data is created **only** when both `APP_ENV=development` and `SEED_DEV_PASSWORD` are explicitly set in your shell environment. Never commit or hardcode a real password.

   **Linux / macOS (bash):**
   ```bash
   python3 database/seed/seed.py
   ```

   **Windows (PowerShell):**
   ```powershell
   py -3 database\seed\seed.py
   ```

4. Start the API from the repository root.

   ```bash
   uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
   ```

   (On Windows PowerShell with the `.venv` active, or via `.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000`.)

   API documentation is available at `http://localhost:8000/docs` when `APP_ENV=development`.

5. In a second terminal, install and start the frontend.

   ```bash
   cd frontend
   npm ci
   npm run dev
   ```

   Open the Vite URL printed in the terminal (normally `http://localhost:5173`). The default API target is `http://localhost:8000`; override it with `VITE_API_BASE_URL` in `frontend/.env.local` if needed.

## Typical workflow

1. Register through `/farmer/register`, log in through `/farmer/login`, and create a farm.
2. Run a biomass estimate for its crop and harvest date.
3. Inspect nearby buyers and ranked buyer recommendations.
4. Log in as a buyer to create a facility profile and post a procurement demand.
5. Use the map and buyer dashboard to inspect nearby farm supply.

## Core calculations

### Yield and biomass

The inference service supplies a predicted yield in tonnes per hectare. Recoverable residue is then calculated as:

```text
biomass (tonnes) = predicted yield × cultivated area × residue ratio × recovery factor
```

The availability period is the stated harvest date through 45 days later. Crop residue/recovery coefficients are seeded for Rice (Paddy), Wheat, Sugarcane, Cotton, and Maize.

### Logistics, price, and matching

- Distance uses the Haversine formula (Earth radius: 6,371 km).
- Transport cost is `distance_km × COST_PER_KM × quantity_tons`; `COST_PER_KM` defaults to ₹5.00 per tonne-km and is configurable in `.env`.
- Estimated price starts from a crop-specific static base price and is adjusted by local system demand/supply ratio, with a ±20% bound.
- The match score weights distance (30%), buyer quantity coverage (20%), offered price (30%), and transport cost (20%). Only demands of the same crop within 100 km are considered by the matching endpoint.

## API overview

<!-- INT-02: Verified against running FastAPI /openapi.json and code auth dependencies -->
All protected routes require an `Authorization: Bearer <access_token>` header. Access tokens are validated for cryptographic signature, expiration, token type segregation (`type: access`), and password-hash fingerprint (`pw_fp`). Password reset tokens are segregated (`type: password_reset`) and strictly rejected by resource routes.

| Area | Endpoint | Method | Access Rule | Auth / Ownership Details |
| :--- | :--- | :---: | :---: | :--- |
| **Health** | `/` | `GET` | Public | Open access; returns API status and OWASP security headers. |
| **Crops** | `/api/crops` | `GET` | Public | Open access; returns list of supported crops and recovery coefficients. |
| **Auth** | `/api/auth/farmer/register` | `POST` | Public | Registers `farmer` (role fixed by endpoint); enforces 10–72 byte letter+digit password and optional Indian mobile regex; IP rate limited (15/min). |
| | `/api/auth/farmer/login` | `POST` | Public | Authenticates farmer credentials; returns Bearer JWT. Rejects non-farmer roles with 401; rate limited (5 failed/min per IP+email). |
| | `/api/auth/buyer/register` | `POST` | Public | Registers `buyer` (role fixed by endpoint); enforces 10–72 byte letter+digit password and optional Indian mobile regex; IP rate limited (15/min). |
| | `/api/auth/buyer/login` | `POST` | Public | Authenticates buyer credentials; returns Bearer JWT. Rejects non-buyer roles with 401; rate limited (5 failed/min per IP+email). |
| | `/api/auth/register` | `POST` | Public | Legacy registration endpoint (`StrictUserRegister` password complexity enforced); IP rate limited (15/min). |
| | `/api/auth/login` | `POST` | Public | Legacy login endpoint; rate limited (5 failed/min per IP+email). |
| | `/api/auth/forgot-password` | `POST` | Public | Rate limited (3 req/hr per IP); returns uniform 200 message without leaking token (logs to console only when `APP_ENV=development`). |
| | `/api/auth/reset-password` | `POST` | Public | Rate limited (5 req/15min per IP); consumes single-use reset token, enforces password complexity, invalidates prior tokens via `pw_fp`. |
| | `/api/auth/me` | `GET` | Authenticated | `get_current_user`; returns caller's own `UserResponse` (`id`, `name`, `email`, `role`, `phone`, `created_at`). |
| **Farms** | `/api/farms` | `POST` | Farmer | `get_current_farmer` (buyers receive 403); creates farm under authenticated farmer. |
| | `/api/farms` | `GET` | Farmer | `get_current_farmer` (buyers receive 403); returns only farms owned by authenticated farmer. |
| | `/api/farms/{id}` | `GET` | Farmer (owner only) | `get_current_farmer` + ownership check (`farm.farmer_id == current_user.id`); returns 403 for non-owner farmers and buyers, 404 if missing. |
| | `/api/farms/{id}/location` | `PATCH` | Farmer (owner only) | `get_current_farmer` + ownership check; updates farm `latitude` and `longitude`. |
| | `/api/farms/{id}` | `DELETE` | Farmer (owner only) | `get_current_farmer` + ownership check; deletes owned farm and cascades related records (403 on non-owner/buyer, 404 if missing). |
| **Predictions** | `/api/predictions/biomass` | `POST` | Owner only | Requires authenticated farm owner (`get_current_user` + `farm.farmer_id == current_user.id`; non-owners/buyers get 403, 404 if farm missing). |
| | `/api/predictions/{farm_id}` | `GET` | Owner only | Requires authenticated farm owner (`get_current_user` + `farm.farmer_id == current_user.id`; non-owners/buyers get 403, 404 if farm missing). |
| **Matching** | `/api/matching/{farm_id}` | `GET` | Owner only | Runs matching engine; requires authenticated farm owner (403 on non-owner/buyer). Returns unredacted matched buyer contact info (Decision D-02). |
| **GIS** | `/api/gis/nearby-buyers` | `GET` | Owner only | Requires authenticated farm owner (403 on non-owner/buyer); `radius_km` bounded `1.0`–`100.0`; redacts non-owner buyer `contact_information`. |
| | `/api/gis/nearby-farms` | `GET` | Buyer (owner only) | `get_current_buyer` (farmers receive 403); bound to buyer's own profile; `radius_km` `1.0`–`100.0`; `D-01` redacts `farmer_id`/`farmer_name`/`farmer_contact` to `null` and rounds coordinates to 2 decimals (`location_approximate: true`) until an application is `accepted`. |
| **Buyers & Demand** | `/api/buyers` | `POST` | Buyer | `get_current_buyer`; creates one industrial facility profile for authenticated buyer. |
| | `/api/buyers/me` | `GET` | Buyer | `get_current_buyer`; returns authenticated buyer's profile. |
| | `/api/buyers/{id}` | `GET` | Any user | `get_current_user`; returns buyer profile, redacting `contact_information` unless requester owns profile. |
| | `/api/buyers/{id}` | `PUT` | Buyer (owner only) | `get_current_buyer` + ownership check (`buyer.user_id == current_user.id`); returns 403 if non-owner, 404 if missing. |
| | `/api/demand` | `POST` | Buyer | `get_current_buyer`; posts procurement demand for authenticated buyer's profile. |
| | `/api/demand` | `GET` | Any user | `get_current_user`; lists active demands, redacting nested buyer `contact_information` for non-owners. |
| | `/api/demand/me` | `GET` | Buyer | `get_current_buyer`; lists demands for authenticated buyer. |
| | `/api/demand/buyer/{buyer_id}` | `GET` | Any user | `get_current_user`; lists demands for `buyer_id`, redacting nested buyer `contact_information` for non-owners. |
| **Procurement** | `/api/procurement/apply` | `POST` | Farmer (farm owner) | `get_current_farmer` + `farm.farmer_id == current_user.id`; stores `farmer_contact` (`null` if empty, no `User.phone` fallback). |
| | `/api/procurement/applications/me` | `GET` | Farmer | `get_current_farmer`; lists caller's own applications. |
| | `/api/procurement/requests/incoming` | `GET` | Buyer | `get_current_buyer`; lists incoming applications for caller's demands (`farmer_contact` is `null` until `accepted`). |
| | `/api/procurement/applications/{app_id}/accept` | `POST` | Buyer (demand owner) | `get_current_buyer` + demand ownership; `pending -> accepted` only (`409` otherwise). |
| | `/api/procurement/applications/{app_id}/reject` | `POST` | Buyer (demand owner) | `get_current_buyer` + demand ownership; `pending -> rejected` only (`409` otherwise). |
| | `/api/procurement/slots` | `GET` | Authenticated | Buyers see own slots (with `farmer_contact`/farm details only after `accepted`); farmers see open `available` slots (without other farmers' contact/farm details) plus own slots. |
| | `/api/procurement/slots` | `POST` | Authenticated | Validates `application_id` ownership/consistency if sent; buyers naming `farm_id` require an active application to own demand (`403`); farmers may book own farm without an application. |
| | `/api/procurement/slots/{slot_id}/book` | `POST` | Farmer (farm owner) | `get_current_farmer` + `farm.farmer_id == current_user.id`; claims unassigned `available` slot (`available -> booked`). |
| | `/api/procurement/slots/{slot_id}/confirm` | `POST` | Buyer (slot owner) | `get_current_buyer` + slot/demand ownership; `booked -> confirmed` only (`409` otherwise). |
| **Assistant** | `/api/chat` | `POST` | Authenticated | `get_current_user`; server-side Gemini assistant (`GEMINI_API_KEY`); rate-limited and returns safe errors without leaking credentials. |

*(Note: `POST /api/auth/login-form-compat` is registered with `include_in_schema=False` for Swagger OAuth2 form compatibility and is intentionally omitted from `/openapi.json`; it is Public and rate-limited at 5 failed attempts/min per IP+email.)*

For detailed threat models and defensive controls, refer to [docs/SECURITY.md](docs/SECURITY.md). Use `/docs` (with `APP_ENV=development`) for interactive OpenAPI exploration.

## Data and ML pipeline

The production yield dataset joins:

- DES district/season crop production statistics (1997–2015), with yield derived as production divided by area.
- IMD district rainfall normals, selected by agricultural season.

After validation, crop filtering, district reconciliation, missing-value handling, and agronomic outlier filtering, the included processed dataset contains **48,214 records** across five target crops and **33 states/UTs**. Its nine columns are `state`, `district`, `crop`, `season`, `area_ha`, `temperature_c`, `rainfall_mm`, `yield_tons_per_ha`, and `year` (`1997`–`2015`, preserved for temporal evaluation and not used as a model feature).

To regenerate the processed data:

```bash
python3 ml/preprocessing/feature_engineering.py
```

To train and compare Linear Regression, Random Forest, Per-Crop Random Forest, and (when OpenMP/XGBoost is available) XGBoost models, then overwrite the serialized model:

```bash
python3 ml/training/train.py
```

Only the crop-yield model is ML; recoverable biomass, pricing, transport cost, and matching use deterministic formulas. On the 80/20 random split (`38,571` train / `9,643` test), **`PerCropRandomForestRegressor`** achieved MAE `1.7428`, RMSE `5.5115`, and R² `0.9398`; on the temporal split (train `<= 2010`, `n=37,649`; test `2011–2015`, `n=10,565`), it achieved pooled MAE `2.241266`, RMSE `6.922536`, and R² `0.909121` (with within-crop temporal R² from `0.312754` for Cotton to `0.655820` for Wheat, improving temporal MAE across all 5 crops over the prior XGBoost baseline). Full provenance, per-crop metrics, and plausibility notes are in [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md), [docs/DATA_INVENTORY.md](docs/DATA_INVENTORY.md), [ml/evaluation/model_comparison.md](ml/evaluation/model_comparison.md), [ml/evaluation/per_crop_metrics.md](ml/evaluation/per_crop_metrics.md), and [ml/evaluation/yield_plausibility.md](ml/evaluation/yield_plausibility.md).

## Testing and checks

From the repository root, with Python 3.10+ dependencies installed:

```bash
PYTHONPATH=. python3 -m pytest -q
```

For frontend static checks:

```bash
cd frontend
npm ci
npm run lint
npm run build
```

The backend test suite covers authentication (`tests/test_authorization.py`, `tests/test_security.py`), farm/buyer flows, prediction persistence, transport/profit math, matching, GIS proximity, multi-crop ML plausibility (`tests/test_bioplan.py`), procurement privacy (`tests/test_procurement_privacy.py`), server-side Gemini chat (`tests/test_chat.py`), and the empirical-data preprocessing path (`tests/test_data_ingestion.py`). *(Note: macOS environments without `libomp` cannot load `XGBRegressor` for the 2 XGBoost candidate tests in `test_data_ingestion.py`, while runtime inference and `PerCropRandomForestRegressor` run purely on `scikit-learn`.)*

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./bioplan.db` | SQLAlchemy connection string. |
| `APP_ENV` | empty (treated as `production`) | Set to `development` for local console reset logs and relaxed `/docs` CSP; missing/other values enforce production security rules. |
| `SEED_DEV_PASSWORD` | unset | Optional password used only when running `database/seed/seed.py` with `APP_ENV=development` to create sample development accounts (unset by default; accounts are normally created via the registration pages). |
| `TRUST_PROXY` | `false` | Set to `true` only behind a trusted reverse proxy so rate limiting honours `X-Forwarded-For`. |
| `JWT_SECRET` | **none (required)** | Signing key for access and reset tokens (minimum 32 chars, non-placeholder; app refuses to start otherwise). |
| `JWT_ALGORITHM` | `HS256` | JWT algorithm. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | Access-token lifetime in minutes. |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | Backend bind settings. |
| `CORS_ALLOWED_ORIGINS` | localhost Vite/React URLs | Comma-separated allowed origins. |
| `COST_PER_KM` | `5.0` | Freight rate used by transport calculations. |
| `GEMINI_API_KEY` | unset | Server-side Google Gemini API key for `POST /api/chat` (never expose via a frontend `VITE_` variable). |
| `GEMINI_MODEL` | `gemini-3.5-flash` | Gemini model ID used by `backend/app/services/chat.py`. |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Frontend-only API base URL. |

`DATA_GOV_IN_API_KEY` appears in `.env.example` for future automated refreshes; the present pipeline uses the committed source files and does not call that service.

## Known limitations

- Runtime weather lookup tries Open-Meteo live conditions (`live_weather`) first for valid farm coordinates, then falls back to IMD district normals in `WeatherData` (`district_normal`, loaded by `ml/data_ingestion/load_weather_db.py`), and finally to explicit defaults (`25.0 °C`, `500.0 mm`, `default_fallback`).
- Training temperature is a seasonal/state climatological approximation, and rainfall in training is a district normal, not observed weather; DES crop data ends in 2015, has no explicit irrigation column, and uses district-level `area_ha`.
- `Sugarcane` `Rabi`/`Summer` inputs are normalized to `Whole Year` at inference time based on empirical dataset distribution (`78.02%` `Whole Year`), and `PerCropRandomForestRegressor` improves temporal MAE across all 5 crops while remaining marginally behind `XGBoost` on pooled temporal RMSE (`6.9225` vs. `6.8625`).
- Only crop yield is ML; residue/recovery factors are grounded in MNRE (SSS-NIBE National Biomass Atlas) and ICAR references in [docs/DATA_INVENTORY.md](docs/DATA_INVENTORY.md), while base prices, freight rate, matching weights, and the 45-day availability window are project assumptions or design choices, and distances are straight-line Haversine.
- Pooled R² is inflated by sugarcane's scale, recent years (2011–2015) are under-predicted, the API's random-split 80% `uncertainty` interval is narrower than temporal spread, and cotton yield units are unverified (`confidence` is `null`).
- `GET /api/gis/nearby-farms` returns reduced buyer-safe farm records (`farmer_id`/`farmer_name`/`farmer_contact` = `null` and 2-decimal coordinates with `location_approximate: true` per `D-01` until an application is `accepted`), while `farm_name` remains populated for `NearbyFarmsTable.jsx` and `BuyerDashboard.jsx`'s `#buyer-slot-farm` dropdown still reads `nearbyFarms` pending frontend alignment; `User.phone` is stored on role registration and returned via `/api/auth/me`, while procurement `farmer_contact` never falls back to `User.phone`; password reset logs tokens only to the dev console (`APP_ENV=development`); access tokens sit in `localStorage`; there are no Alembic migrations, Dockerfiles, or CI workflows.

See [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) for the full sourced list.

## Further documentation

- [Known limitations](docs/KNOWN_LIMITATIONS.md)
- [Dataset notes](docs/dataset_notes.md)
- [Data sources and provenance](docs/DATA_SOURCES.md)
- [Data inventory and assumption audit](docs/DATA_INVENTORY.md)
- [Pricing assumptions](docs/pricing_notes.md)
- [Transport-cost assumptions](docs/transport_cost_notes.md)

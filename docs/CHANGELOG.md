# Changelog

All notable changes and verified baselines for BioPlan AI (`github.com/GargiLaulkar/BIOMASS`) are documented in this file.

## [v0.2-data-foundation] - 2026-12-02 (INT-00)

### Added / Baseline
- Fast-forwarded `main` from `881c904` to `50cb698` (`feat(frontend): add landing page`), restoring `frontend/src/pages/LandingPage.jsx` and resolving blocker `B-01`.
- Tagged `50cb698` with annotated tag `v0.2-data-foundation`.
- Added `docs/MASTER_HANDOFF.md` (copied from `origin/member2:BIOPLAN_AI_MASTER_HANDOFF.md` with Section 5 and Section 6 updated for `INT-00`).
- Added `docs/CHANGELOG.md`.

### Verification (Clean Clone of `50cb698`)
- Backend (`pytest -q` in fresh `.venv` from `requirements.txt`): **35 passed, 64 warnings**.
- Frontend build (`cd frontend && npm ci && npm run build`): **succeeded** (chunk size warning only).
- Frontend lint (`cd frontend && npm run lint`): **27 warnings, 1 error** (`react-hooks(rules-of-hooks)` at `frontend/src/layouts/AuthLayout.jsx` line 18; accepted as a known, pre-existing exception for Sprint 1).

### Open Items Recorded at Baseline
1. **Frontend lint error (Member 4, fix under `FE-02`):** `react-hooks(rules-of-hooks)` error at `frontend/src/layouts/AuthLayout.jsx` line 18 (plus 27 lint warnings).
2. **Frontend dependency audit (Member 4):** `npm ci` reported 4 high severity vulnerabilities, not yet examined.
3. **ML model version skew warning (Member 3):** `scikit-learn` unpickle warning (`ml/models/yield_model.pkl` saved with `1.9.0`, installed `1.9.1`).

## [INT-01] - 2026-12-02

### Merged & Hardened (Member 2 Security Integration)
- Merged `origin/member2` (`dff6e11`) into `m1/int-01-merge-member2` with a merge commit preserving Member 2's history (`SEC-00` to `SEC-07`, `SEC-09`, `SEC-10`, `SEC-12`).
- Removed duplicate root `BIOPLAN_AI_MASTER_HANDOFF.md` (kept `docs/MASTER_HANDOFF.md`). Retained `PHASES.md` pending Member 2 / team lead confirmation.
- Closed security review findings `P1`–`P10` with failing tests written first:
  - **P1:** Rejected known placeholder secrets (including `.env.example` `REPLACE_WITH_*` placeholders) in `backend/app/auth_utils.py` and updated `.env.example` placeholder to `REPLACE_WITH_SECURE_64_CHAR_HEX_KEY`.
  - **P2:** Applied `"[Contact details available upon confirmed match]"` redaction for non-owners on `GET /api/demand`, `GET /api/demand/buyer/{buyer_id}`, and `GET /api/gis/nearby-buyers`; kept unredacted buyer contact details in `GET /api/matching/{farm_id}` for the farm owner (Decision `D-02`).
  - **P3:** Restricted `GET /api/farms` and `GET /api/farms/{id}` to farmer-only, owner-only (`get_current_farmer` + ownership check).
  - **P4:** Removed `latitude`/`longitude` query overrides from `GET /api/gis/nearby-farms` (bound strictly to the logged-in buyer's own profile) and bounded `radius_km` to `1.0`–`100.0` on both `/api/gis/nearby-farms` and `/api/gis/nearby-buyers`.
  - **P5 & P10:** Ignored `X-Forwarded-For` unless `TRUST_PROXY=true`; tracked failed logins per `(IP, email)` and cleared only that pair on success; added IP rate limiting on `POST /api/auth/reset-password` and registration endpoints (`/api/auth/register`, `/api/auth/farmer/register`, `/api/auth/buyer/register`).
  - **P6:** Required explicit `APP_ENV=development` and `SEED_DEV_PASSWORD` to seed demo accounts in `database/seed/seed.py` (no fallback password; crops still seed when skipped); treated missing `APP_ENV` as production in `backend/app/main.py` and `backend/app/api/auth.py`; added empty `APP_ENV=` and `SEED_DEV_PASSWORD=` (plus `TRUST_PROXY=false`) to `.env.example`.
  - **P7:** Enforced `validate_password_complexity` on legacy `POST /api/auth/register` and `POST /api/auth/reset-password` via additive schemas `StrictUserRegister` and `StrictResetPasswordRequest`.
  - **P8:** Embedded an HMAC-SHA256 fingerprint (`pw_fp`, keyed with `JWT_SECRET`) of `user.password_hash` into access and password-reset tokens and verified it on use, invalidating old access tokens and unused reset tokens upon password reset without schema changes.
  - **P9:** Omitted `Content-Security-Policy` on `/docs`, `/redoc`, and `/openapi.json` only when `APP_ENV=development`, preserving it everywhere else and in production.

### Open Items Recorded at INT-01
1. **Contract C-04 (reduced farm payload on `GET /api/gis/nearby-farms`):** Deferred for a joint change with Member 4 (`BuyerDashboard.jsx` / `BiomassMap.jsx` currently rely on `FarmResponse` fields).
2. **ML fallback & test assertion change (Member 3 review):** Member 2 modified `ml/training/train.py` (silent fallback when `xgboost` fails to load) and lowered the yield lower-bound assertion in `tests/test_bioplan.py` from `3.0` to `2.0`.
3. **Frontend changes in Member 2's branch (Member 4 review):** `frontend/src/components/Navbar.jsx`, `frontend/src/components/Sidebar.jsx`, and `frontend/src/context/AuthContext.jsx` were modified by Member 2 (logout redirect and navbar sign-out button).
4. **SEC-08 (refresh tokens):** Deferred / out of scope for `INT-01`.

## [INT-02] - 2026-12-02

### Documentation Truth Pass & Member 3 Handoff
- Verified all endpoints against the running FastAPI `/openapi.json` and code auth/ownership dependencies (`README.md`, `PROJECT.md`, `docs/SECURITY.md`, `docs/MASTER_HANDOFF.md`), adding missing routes (`DELETE /api/farms/{id}`, `PUT /api/buyers/{id}`) and clarifying `get_current_user` + farm-ownership vs `get_current_farmer` enforcement.
- Fixed `README.md`: removed local machine file-URI link and literal seed password, added PowerShell & bash setup steps requiring a valid `JWT_SECRET` in `.env` and shell-exported `APP_ENV=development` + `SEED_DEV_PASSWORD` when running `database/seed/seed.py` directly (since `seed.py` does not call `load_dotenv()`), updated configuration & limitations, and enforced the honesty rule (only the yield model is ML).
- Updated `docs/SECURITY.md`: corrected buyer contact redaction string to `"[Contact details available upon confirmed match]"` (`REDACTED_CONTACT_INFO` in `backend/app/api/buyers.py`), added all rate limits (`register`, `reset-password`, `(IP, email)` login tracking, `TRUST_PROXY`), `pw_fp` token invalidation, `/docs` dev-only CSP omission, and removed inaccurate default seed password text.
- Updated `docs/API_CONTRACTS.md`: added implementation status (`IMPLEMENTED`, `PARTIAL`, `PLANNED`) and proving files for `C-01`–`C-06`, removed unstored `"phone"` from the `C-01` registration response example, and aligned error messages and field limits (`company_name` max 100, `name` control-char gap, `429` message) with `schemas.py` and `auth.py`.
- Updated `PROJECT.md` API summary, limitations, testing coverage (**75 tests**), and installation instructions to match `main` (`7294dab`).
- Updated `docs/MASTER_HANDOFF.md` for the 3-person team (merging former Member 4 into Member 3 across Sections 4.4 and 7), recorded Member 1 commits (`50cb698`/`v0.2-data-foundation`, `c5c2ad6`/`7582975`, `050ea5e`/`99509f6`/`5697ab1`, `f6a6403`/`7294dab`), updated Section 6 (`B-01`, `SEC-01`–`SEC-12`, `P1`–`P10` done; open items including `C-04`, `phone`, per-process state, `train.py` fallback, `BuyerDashboard` `farm_crops` mismatch, `seed.py`, `C-05` `name`/`company_name` gaps, frontend honesty-wording list, `AuthLayout.jsx` lint error, 4 high npm vulnerabilities, scikit-learn `1.9.0`/`1.9.1`), updated Sections 12, 13 (`D-01`–`D-06` status table with only `D-02` `DECIDED`), and 14, and added the prioritised Member 3 starting list.
- Replaced legacy local file-URI links in `docs/DATA_INVENTORY.md` and `docs/DATA_SOURCES.md` with relative paths and updated `docs/DATA_INVENTORY.md` line 38 from `Random Forest Regressor` to `XGBoost Regressor` (matching `ml/evaluation/model_comparison.md` and `ml/models/yield_model.pkl`).

## [INT-04] - 2026-12-04

### Procurement & GIS Privacy Hardening
- **Defect 1 (`POST /api/procurement/slots`):** Buyers naming a `farm_id` now require an active (`pending` or `accepted`) application from that farm to a demand owned by the calling buyer (`403` otherwise); slot responses hide `farmer_contact`, `farmer_name`, and farm details unless the linked application is `accepted`. Farmers may create or claim slots for their own farms (`farm.farmer_id == current_user.id`) without a prior application.
- **Defect 2 (`application_id` & slot isolation):** `application_id` on `POST /api/procurement/slots` is validated for existence (`404`), caller ownership (`403`), non-rejected status (`400`), and `demand_id`/`farm_id`/`buyer_id` consistency (`400`). `GET /api/procurement/slots` and `GET /api/procurement/requests/incoming` never expose `farmer_contact` to other farmers or to buyers prior to `accepted` status (`D-02`).
- **Defect 3 (`GET /api/gis/nearby-farms`, `C-04` / `D-01`):** Added `NearbyFarmSummary` in `backend/app/schemas/schemas.py` and updated `backend/app/api/gis.py` so buyers receive `farmer_id: null`, `farmer_name: null`, `farmer_contact: null`, coordinates rounded to 2 decimal places, and `location_approximate: true` until an application from that farm to the calling buyer is `accepted` (revealing exact coordinates, `farmer_id`, `farmer_name`, and `farmer_contact` with `location_approximate: false` thereafter).
- **Defect 4 (State & ownership checks):** Restricted application transitions to `pending -> accepted` and `pending -> rejected` (`409` otherwise), slot confirmation to `booked -> confirmed` with `farm_id` present (`409` otherwise), and checked buyer/demand ownership on slot creation and confirmation.
- **Defect 5 (`User.phone` fallback removed):** Removed `User.phone` fallbacks from `apply_for_request`, `_serialize_application`, `_serialize_slot`, and `get_nearby_farms`; empty `farmer_contact` now returns `null`.
- **Defect 6 & 7 (Docs & standalone test):** Updated `docs/SECURITY.md`, `docs/API_CONTRACTS.md`, `README.md`, `docs/MASTER_HANDOFF.md` (Sections 6 and 13 with `D-01`/`D-02` `DECIDED` and Member 3 frontend follow-ups), and `AUDIT_REPORT.md` (verified counts and removed local `D:\` path). Added test `JWT_SECRET` setup in `tests/test_bioplan.py` so it passes standalone, updated `test_gis_nearby_farms` line 577 for `D-01`, and added `tests/test_procurement_privacy.py` (7 tests; **108 passed** total).

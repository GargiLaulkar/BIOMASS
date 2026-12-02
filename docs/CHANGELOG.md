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

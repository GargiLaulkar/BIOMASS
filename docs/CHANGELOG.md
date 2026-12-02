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

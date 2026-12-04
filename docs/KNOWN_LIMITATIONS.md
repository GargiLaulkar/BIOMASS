# Known limitations (status as of 2026-12-04)

## (a) Model and data

- Pooled overall R² (0.939292 random split, 0.910692 temporal split) is inflated by sugarcane's higher yield scale; per-crop temporal-split test metrics (2011–2015) show modest within-crop skill: Cotton MAE 0.701246 t/ha / R² -0.098165 (n=884), Maize MAE 0.906917 t/ha / R² 0.192990 (n=3288), Rice (Paddy) MAE 0.609964 t/ha / R² 0.204052 (n=3316), Sugarcane MAE 12.049017 t/ha / R² 0.577607 (n=1520), and Wheat MAE 0.552371 t/ha / R² 0.514498 (n=1557) (source: ml/evaluation/per_crop_metrics.md).
- The yield model systematically under-predicts recent years (2011–2015), with positive mean bias (actual minus predicted) across every crop: Cotton +0.379249 t/ha, Maize +0.629005 t/ha, Rice (Paddy) +0.404289 t/ha, Sugarcane +3.173426 t/ha, and Wheat +0.311531 t/ha (source: ml/evaluation/per_crop_metrics.md).
- The stored 80% uncertainty interval returned by the API is derived from random-split held-out residuals and is optimistic compared with temporal-split (2011–2015) residual intervals: Cotton 2.029969 vs 2.125499 t/ha (1.047x wider), Maize 1.969989 vs 2.634762 t/ha (1.337x wider), Rice (Paddy) 1.473013 vs 1.554756 t/ha (1.055x wider), Sugarcane 29.093719 vs 32.999510 t/ha (1.134x wider), and Wheat 1.379076 vs 1.559427 t/ha (1.131x wider) (source: ml/evaluation/model_comparison.md).
- Training and runtime weather inputs are not observed seasonal weather: rainfall is an IMD district climatological normal and temperature is a seasonal baseline plus state thermal offset (source: ml/preprocessing/feature_engineering.py).
- Historical crop production training data ends in 2015 (48,214 rows covering 1997–2015), and `year` is not used as a model feature, so estimates reflect 1997–2015 patterns rather than coming-season conditions (source: ml/data/processed/manifest.json).
- Loading IMD district normals via `load_weather_db` populates 3,180 rows across 636 districts (skipping 5 unmatched rows), leaving 233 of 651 raw processed `(state, district)` pairs (231 of 649 after district-name reconciliation) without a `WeatherData` row so predictions there use `default_fallback` (25.0 °C, 500.0 mm) (source: ml/data_ingestion/load_weather_db.py).
- Source crop yield units remain unverified against external published references: Cotton (`Cotton(lint)`) carries verdict "suspect: Production may be in a different cotton unit (possible lint/bales mismatch)", Sugarcane carries "units consistent and plausible", and Maize, Rice (Paddy), and Wheat carry "cannot judge" (source: ml/evaluation/yield_plausibility.md).

## (b) Assumptions

- Only crop yield is estimated by the trained ML pipeline; recoverable biomass, market price, transport cost, and buyer match scores use deterministic formulas whose coefficients, prices, freight rate, score weights, and 45-day availability window are project assumptions or design choices (except Rice and Wheat residue ratios, which match SSS-NIBE (MNRE) National Biomass Atlas crop-residue ratios, `https://nibe.res.in/english/pdf/Crops-CRR-and-CV.xlsx`, file accessed 2026-12-04; publication year not stated in the fetched file) as listed in the assumption register (source: docs/DATA_INVENTORY.md).
- Spatial searches and transport-cost calculations use straight-line Haversine distance (`R = 6371.0` km) rather than road network distance or vehicle routing (source: database/db.py).
- Seeded farm, buyer, and procurement-demand records around Ludhiana are synthetic development fixtures rather than verified operational market participants (source: database/seed/seed.py).

## (c) Privacy and security

- `GET /api/gis/nearby-farms` still returns full `FarmResponse` objects (`id`, `farmer_id`, `farm_name`, `latitude`, `longitude`, `area`, `district`, `state`, `created_at`, `farm_crops`, `biomass_predictions`) on the wire because backend contract C-04 is not yet implemented, even though the buyer UI renders only reduced fields (`district`, `state`, `farm_crops`, biomass, distance) and plots no farm pins (source: backend/app/api/gis.py).
- Optional `phone` numbers submitted at farmer/buyer registration are validated by `FarmerRegisterRequest`/`BuyerRegisterRequest` but are neither persisted on `User` nor returned in `UserResponse` (source: backend/app/schemas/schemas.py).
- Password recovery does not send emails or SMS/OTPs; when `APP_ENV=development`, the reset token is printed only to the server console/logger (source: backend/app/api/auth.py).
- Frontend authentication stores the 24-hour JWT (`bioplan_token`) and user summary (`bioplan_user`) in browser `localStorage` without refresh-token rotation or server-side token revocation (source: frontend/src/context/AuthContext.jsx).
- Authentication rate-limiting buckets and consumed password-reset token JTIs are stored in process-local Python memory, so multi-worker deployments require an external shared store (source: backend/app/api/auth.py).

## (d) Engineering and operations

- Database tables are created automatically on FastAPI startup via `Base.metadata.create_all`, with no Alembic migration scripts or PostGIS spatial index setup in the repository (source: backend/app/main.py).
- No Dockerfiles, Compose manifests, or CI workflow configurations exist in the repository for containerised or automated deployment (source: README.md).

## (e) Not verified

- Hindi and Marathi UI translations in the locale JSON files have not been reviewed by native speakers (source: frontend/src/locales/hi.json).
- UtilityBar provides `A−` / `A` / `A+` text-size scaling via `data-text-size` on `rem`-based CSS tokens (Leaflet map internals and Chart.js canvas labels do not scale), `DialogFrame` implements `Escape`-to-close, `Tab`/`Shift+Tab` focus trapping, and focus restoration in code, and Vite SSR smoke checks pass in `en`/`hi`/`mr`; however, real-browser testing, keyboard/screen-reader testing, interactive map/360 px viewport checks, and a full WCAG audit have not been done (source: frontend/src/components/DialogFrame.jsx).

Update this file if later tasks change any of these facts.

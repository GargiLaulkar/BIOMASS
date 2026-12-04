# Data Inventory — BioPlan AI Repository

This document contains a comprehensive, verified inventory of every dataset, table, constant, formula, and mock/fixture currently utilized or defined across the BioPlan AI codebase. Every classification is verified directly against actual source code lines.

---

## 1. Inventory Classification Taxonomy

- **Real**: Empirically measured, observed, or authoritative real-world data from an external agency or verified source.
- **Generated**: Created programmatically via synthetic equations, random sampling, or mathematical simulation.
- **Mock**: Placeholder values or empty data containers standing in for unintegrated external services (e.g., weather fallbacks, dummy values).
- **Hardcoded**: Static numerical or string values embedded directly within application logic or seed scripts without empirical provenance.
- **Calculated**: Derived deterministically at runtime via mathematical formulas or algorithmic transformation of inputs.
- **Test Fixture**: Ephemeral in-memory test setups, mock inputs, or fixture objects used exclusively during test execution.

---

## 2. Comprehensive Inventory Table

| Item / Data Entity | Code / File Location | Classification | Verified Details & Provenance |
| :--- | :--- | :--- | :--- |
| **Crop Yield Training Dataset** | [`ml/data/processed/crop_yield_weather_processed.csv`](../ml/data/processed/crop_yield_weather_processed.csv) | **Real** | 48,214 empirical rows produced by `run_pipeline()` from DES APY raw data (246,091 rows, 1997–2015) merged with IMD district rainfall normals (641 districts), including a `year` column (1997–2015, not used as a model feature). Documented in [`docs/DATA_SOURCES.md`](DATA_SOURCES.md) and [`docs/dataset_notes.md`](dataset_notes.md). The legacy `ml/data/crop_yield_generated.csv` file was deleted under `DATA-06` (`D-04`); `generate_agricultural_data()` in [`ml/training/train.py`](../ml/training/train.py) is retained for test-fixture generation only. |
| **DES APY Raw Crop Production Data** | [`ml/data/raw/crop_yield_des/crop_production.csv`](../ml/data/raw/crop_yield_des/crop_production.csv) | **Real** | 246,091 rows, 1997–2015, pan-India (33 States/UTs, 646 districts). Publishing authority: Directorate of Economics and Statistics (DES), Ministry of Agriculture & Farmers Welfare, GoI. License: NDSAP / OGD India. Manifest: [`ml/data/raw/crop_yield_des/manifest.json`](../ml/data/raw/crop_yield_des/manifest.json). |
| **IMD Subdivision Rainfall Time-Series** | [`ml/data/raw/imd_weather/rainfall_in_india_1901_2015.csv`](../ml/data/raw/imd_weather/rainfall_in_india_1901_2015.csv) | **Real** | 4,116 rows covering 36 meteorological subdivisions, 1901–2015. Publishing authority: India Meteorological Department (IMD), Ministry of Earth Sciences, GoI. Citation: Pai et al. (2014), MAUSAM 65(1). |
| **IMD District Rainfall Normals** | [`ml/data/raw/imd_weather/district_wise_rainfall_normal.csv`](../ml/data/raw/imd_weather/district_wise_rainfall_normal.csv) | **Real** | 641 rows, one per administrative district, standard climate normals (monthly + seasonal mm). Used as the primary weather feature source in feature engineering. |
| **Crop Residue Ratios & Recovery Factors** | [`database/seed/seed.py:28-38`](../database/seed/seed.py#L28-L38), [`database/models.py`](../database/models.py) | **Partially Sourced / Hardcoded** | Rice (`1.5`) and Wheat (`1.5`) residue ratios match SSS-NIBE (MNRE) National Biomass Atlas crop-residue ratios, `https://nibe.res.in/english/pdf/Crops-CRR-and-CV.xlsx`, file accessed `2026-12-04` (publication year not stated in the fetched file). Sugarcane (`0.2`), Cotton (`2.75`), Maize (`1.5`) residue ratios differ from SSS-NIBE values, and all five recovery factors (`0.5`, `0.3`, `0.8`, `0.8`, `0.4`) are unsourced project assumptions. See Section 4 (`DATA-05`). |
| **Base Market Prices (`BASE_PRICES`)** | [`backend/app/pricing/estimate.py:5-12`](../backend/app/pricing/estimate.py#L5-L12) | **Hardcoded (Project Assumption)** | Static dictionary in INR/tonne: Rice ₹2,800, Wheat ₹2,400, Sugarcane ₹1,800, Cotton ₹3,200, Maize ₹2,100; fallback ₹2,000. Documented in [`docs/pricing_notes.md`](pricing_notes.md). |
| **Weather Input in Biomass Forecasting** | [`backend/app/services/biomass.py:12-76`](../backend/app/services/biomass.py#L12-L76) | **Real Normals / Explicit Fallback** | Uses `WeatherData` (`source="district_normal"`) when a district row exists; otherwise uses `DEFAULT_TEMPERATURE_C = 25.0` °C and `DEFAULT_RAINFALL_MM = 500.0` mm (`source="default_fallback"`). |
| **Database `WeatherData` Table** | [`database/models.py:66-82`](../database/models.py#L66-L82), [`ml/data_ingestion/load_weather_db.py`](../ml/data_ingestion/load_weather_db.py) | **IMD Normals + Temp Approximation** | Populated via `load_weather_db` with 3,180 rows across 636 districts (IMD rainfall normals + seasonal/state temperature approximation). 233 of 651 raw processed `(state, district)` pairs lack a weather row. |
| **Seeded Farm Location & Details** | [`database/seed/seed.py:86-106`](../database/seed/seed.py#L86-L106) | **Hardcoded / Mock** | Seeds 1 default farm ("Golden Wheat Farm", Ludhiana, Punjab: lat `30.9002`, lon `75.8572`, 5.5 ha) with 5.0 ha Kharif Rice. |
| **Seeded Buyer Facilities & Demands** | [`database/seed/seed.py:114-205`](../database/seed/seed.py#L114-L205) | **Hardcoded / Mock** | Seeds 8 industrial buyer profiles with offsets around Ludhiana (lat `30.52` to `31.32`, lon `75.57` to `76.22`) and static procurement tenders (100–500 MT, ₹1,800–₹3,600/MT). |
| **Freight Transport Rate (`COST_PER_KM`)** | [`backend/app/logistics/cost.py:7`](../backend/app/logistics/cost.py#L7), [`.env.example`](../.env.example) | **Hardcoded (Project Assumption)** | Default ₹5.0 per tonne-km (configurable via `.env` `COST_PER_KM`). Not sourced from a freight rate survey. |
| **Matching Engine Weights & Radius Caps** | [`backend/app/matching/engine.py:12-15, 22`](../backend/app/matching/engine.py#L12-L15) | **Hardcoded** | `WEIGHT_DISTANCE = 0.3`, `WEIGHT_QUANTITY = 0.2`, `WEIGHT_PRICE = 0.3`, `WEIGHT_TRANSPORT = 0.2`. `max_radius = 100.0 km`, max transport freight = ₹500/ton. |
| **Geodesic Haversine Distance Calculation** | [`database/db.py:13-27`](../database/db.py#L13-L27) | **Calculated** | Pure mathematical implementation using spherical trigonometry ($R = 6371.0\text{ km}$) registered as custom SQL function in SQLite connection engine. |
| **Dynamic Biomass Yield Calculation** | [`backend/app/services/biomass.py:45`](../backend/app/services/biomass.py#L45) | **Calculated** | Deterministic agricultural residue equation: $\text{Biomass (MT)} = \text{Yield (MT/ha)} \times \text{Area (ha)} \times \text{Residue Ratio} \times \text{Recovery Factor}$. |
| **Dynamic Market Price Adjustment** | [`backend/app/pricing/estimate.py:53-62`](../backend/app/pricing/estimate.py#L53-L62) | **Calculated** | Adjusts base price by $\pm 10\%$ per ratio deviation when $\text{Demand}/\text{Supply} > 1.2$ or $< 0.8$ (bounded at $\pm 20\%$). |
| **Match Scoring & Net Profit Calculation** | [`backend/app/matching/engine.py:17-51, 117`](../backend/app/matching/engine.py#L17-L51) | **Calculated** | $\text{Expected Profit} = (\text{Quantity} \times \text{Offered Price}) - \text{Transport Cost}$. Score combines 4 weighted sub-metrics normalized to 100. |
| **ML Inference Service** | [`ml/inference.py:17-39`](../ml/inference.py#L17-L39) | **Calculated (ML Pipeline)** | Runs Scikit-learn Pipeline (`ColumnTransformer` + XGBoost Regressor) loaded from [`ml/models/yield_model.pkl`](../ml/models/yield_model.pkl). As of Prompt 01b, the model is **retrained on empirical DES + IMD data** (48,214 real rows). Prior R²=0.9911 on synthetic data is superseded; see [`ml/evaluation/model_comparison.md`](../ml/evaluation/model_comparison.md) for current honest metrics. |
| **Test Fixtures & SQLite In-Memory DB** | [`tests/test_bioplan.py:22-62`](../tests/test_bioplan.py#L22-L62) | **Test Fixture** | Ephemeral in-memory SQLite database (`sqlite:///:memory:`) and temporary mock farmers, buyers, and crops used during pytest runs. |

---

## 3. Findings & Current Status

1. **Real Agricultural Yield Data — RESOLVED (Prompt 01b)**: The yield prediction model is now trained on 48,214 empirical DES APY rows (1997–2015) merged with IMD district rainfall normals. The prior synthetic generator is deprecated from the production path. Honest R² on real data is lower than the synthetic 0.9911 — this is expected and correct.
2. **Weather Ingestion — RESOLVED WITH COVERAGE GAPS (`DATA-01`)**: `ml/data_ingestion/load_weather_db.py` loads IMD district rainfall normals and the seasonal/state temperature approximation into `WeatherData` (3,180 rows across 636 districts). Districts without a row (233 of 651 raw processed pairs; 231 reconciled) use explicit `default_fallback` (`25.0` °C / `500.0` mm).
3. **Seeded Geographic Scope — EXPANDED**: The processed training dataset covers 33 States/UTs and hundreds of districts pan-India (not just Punjab). The seeded farm and buyer locations remain concentrated in Punjab for the application layer.

---

# DATA-05

## 4. Assumption Register

Every numeric assumption and design parameter in `backend/` and `database/` is inventoried below (verified `2026-12-04`).

| Name | Current value | Location (`file:line`) | What it does | Status |
|---|---|---|---|---|
| `Rice (Paddy)` residue ratio | `1.5` | `database/seed/seed.py:29` | Multiplies predicted rice yield to gross residue | **sourced** (`SSS-NIBE (MNRE) National Biomass Atlas crop-residue ratios, https://nibe.res.in/english/pdf/Crops-CRR-and-CV.xlsx, file accessed 2026-12-04 (publication year not stated in the fetched file)` — Rice Straw CRR = 1.5) |
| `Wheat` residue ratio | `1.5` | `database/seed/seed.py:31` | Multiplies predicted wheat yield to gross residue | **sourced** (`SSS-NIBE (MNRE) National Biomass Atlas crop-residue ratios, https://nibe.res.in/english/pdf/Crops-CRR-and-CV.xlsx, file accessed 2026-12-04 (publication year not stated in the fetched file)` — Wheat Stalks CRR = 1.5) |
| `Sugarcane` residue ratio | `0.2` | `database/seed/seed.py:33` | Multiplies predicted sugarcane yield to gross residue | **project assumption** (published value differs: Bagasse 0.33, Tops and Leaves 0.05 — SSS-NIBE (MNRE) National Biomass Atlas crop-residue ratios, file accessed 2026-12-04, publication year not stated in the fetched file) |
| `Cotton` residue ratio | `2.75` | `database/seed/seed.py:35` | Multiplies predicted cotton yield to gross residue | **project assumption** (published value differs: Stalks 3.8, Boll Shell 1.1, Husk/Leaves 1.1 — SSS-NIBE (MNRE) National Biomass Atlas crop-residue ratios, file accessed 2026-12-04, publication year not stated in the fetched file) |
| `Maize` residue ratio | `1.5` | `database/seed/seed.py:37` | Multiplies predicted maize yield to gross residue | **project assumption** (published value differs: Stalks 2.0, Cobs 0.3, Leaves 0.12 — SSS-NIBE (MNRE) National Biomass Atlas crop-residue ratios, file accessed 2026-12-04, publication year not stated in the fetched file) |
| `Rice (Paddy)` recovery factor | `0.5` | `database/seed/seed.py:29` | Fraction of gross rice residue assumed recoverable | **project assumption** |
| `Wheat` recovery factor | `0.3` | `database/seed/seed.py:31` | Fraction of gross wheat residue assumed recoverable | **project assumption** |
| `Sugarcane` recovery factor | `0.8` | `database/seed/seed.py:33` | Fraction of gross sugarcane residue assumed recoverable | **project assumption** |
| `Cotton` recovery factor | `0.8` | `database/seed/seed.py:35` | Fraction of gross cotton residue assumed recoverable | **project assumption** |
| `Maize` recovery factor | `0.4` | `database/seed/seed.py:37` | Fraction of gross maize residue assumed recoverable | **project assumption** |
| Seeded farm & buyer fixtures | `5.5` ha, `5.0` ha, 8 buyers (`80`–`500` t, `1800`–`3600` ₹/t) | `database/seed/seed.py:99-307` | Synthetic local development accounts, farm, facilities, and demands | **project assumption** |
| `BASE_PRICES["Rice (Paddy)"]` | `2800.0` INR/t | `backend/app/pricing/estimate.py:7` | Base indicative price for paddy residue | **project assumption** |
| `BASE_PRICES["Wheat"]` | `2400.0` INR/t | `backend/app/pricing/estimate.py:8` | Base indicative price for wheat residue | **project assumption** |
| `BASE_PRICES["Sugarcane"]` | `1800.0` INR/t | `backend/app/pricing/estimate.py:9` | Base indicative price for sugarcane residue | **project assumption** |
| `BASE_PRICES["Cotton"]` | `3200.0` INR/t | `backend/app/pricing/estimate.py:10` | Base indicative price for cotton residue | **project assumption** |
| `BASE_PRICES["Maize"]` | `2100.0` INR/t | `backend/app/pricing/estimate.py:11` | Base indicative price for maize residue | **project assumption** |
| Unknown-crop base price fallback | `2000.0` INR/t | `backend/app/pricing/estimate.py:19` | Default base price if `biomass_type` not in `BASE_PRICES` | **project assumption** |
| Supply-fallback yield | `4.0` t/ha | `backend/app/pricing/estimate.py:45` | Assumed yield when computing supply without ML predictions | **project assumption** |
| Price demand/supply deadband & slope/cap | `> 1.2`, `< 0.8`, `0.10`, `±0.20` | `backend/app/pricing/estimate.py:57-64` | Keeps base price unchanged in `[0.8, 1.2]`; scales ±10%/unit capped at ±20% | **design choice** |
| Price rounding | `2` decimals | `backend/app/pricing/estimate.py:67` | Rounds estimated price in INR/t | **design choice** |
| `COST_PER_KM` default | `5.0` INR/km/t | `backend/app/logistics/cost.py:7` | Linear freight rate per km per tonne (overridable via env) | **project assumption** |
| Transport cost rounding | `2` decimals | `backend/app/logistics/cost.py:16` | Rounds transport cost in INR | **design choice** |
| `WEIGHT_DISTANCE` | `0.3` | `backend/app/matching/engine.py:13` | Weight of distance sub-score in match score | **design choice** |
| `WEIGHT_QUANTITY` | `0.2` | `backend/app/matching/engine.py:15` | Weight of quantity-coverage sub-score in match score | **design choice** |
| `WEIGHT_PRICE` | `0.3` | `backend/app/matching/engine.py:17` | Weight of price sub-score in match score | **design choice** |
| `WEIGHT_TRANSPORT` | `0.2` | `backend/app/matching/engine.py:19` | Weight of transport sub-score in match score | **design choice** |
| `max_radius` / `max_radius_km` | `100.0` km | `backend/app/matching/engine.py:27,63` | Same-crop matching search cap & distance-score denominator | **design choice** |
| `qty_score` floor | `0.1` t | `backend/app/matching/engine.py:35` | Denominator floor for farm quantity | **design choice** |
| `price_score` floor & cap | `1.0` INR/t, `1.5` cap | `backend/app/matching/engine.py:39-40` | Denominator floor & upper cap on price ratio score | **design choice** |
| `max_reasonable_transport` ceiling | `500.0` INR/t | `backend/app/matching/engine.py:45` | Reference transport ceiling (`500.0 * farm_qty`) in score | **design choice** |
| `match_score` scale & rounding | `100.0`, `1` decimal | `backend/app/matching/engine.py:57,60` | Normalises score to 0–100 and rounds to 1 decimal | **design choice** |
| Matching fallback yield | `4.0` t/ha | `backend/app/matching/engine.py:88` | Assumed yield when matching runs before any prediction | **project assumption** |
| Match distance & biomass rounding | `2` decimals | `backend/app/matching/engine.py:154,170` | Rounds persisted `distance_km` and returned `biomass_quantity` | **design choice** |
| `DEFAULT_TEMPERATURE_C` | `25.0` °C | `backend/app/services/biomass.py:12` | Explicit fallback temperature when no district weather row exists | **project assumption** |
| `DEFAULT_RAINFALL_MM` | `500.0` mm | `backend/app/services/biomass.py:13` | Explicit fallback rainfall when no district weather row exists | **project assumption** |
| Harvest-date season fallback | Months `[11,12,1,2,3,4]` → `Rabi`, else `Kharif` | `backend/app/services/biomass.py:34` | Infers season from harvest month if no `FarmCrop` row exists | **design choice** |
| Biomass availability window | `+45` days | `backend/app/services/biomass.py:117` | Sets `availability_end = harvest_date + 45 days` | **project assumption** |
| Stored prediction rounding | `2` decimals | `backend/app/services/biomass.py:122,131` | Rounds `predicted_yield` and `biomass_quantity` | **design choice** |
| Earth spherical radius `R` | `6371.0` km | `database/db.py:18` | Mean Earth radius used in SQLite Haversine distance | **standard constant** |
| Missing-coord sentinel distance | `999999.0` km | `database/db.py:15` | Sentinel returned if lat/lon is `None` | **design choice** |
| GIS query radius default & bounds | `50.0` km (`1.0`–`100.0`) | `backend/app/api/gis.py:32,69` | Query parameter default and range on GIS endpoints | **design choice** |
| GIS distance rounding | `2` decimals | `backend/app/api/gis.py:61,103` | Rounds `distance_km` in nearby-buyers/farms responses | **design choice** |

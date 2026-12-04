# Dataset Notes & Feature Columns

> **Status (updated Prompt 01b):** The yield prediction model is now trained on
> **empirical, real-world data**. The synthetic generator described in previous
> versions of this file has been retired from the production training path.
> See [`docs/DATA_SOURCES.md`](DATA_SOURCES.md) for full provenance of all real data sources.

---

## Real Training Data (Current)

The processed training dataset at `ml/data/processed/crop_yield_weather_processed.csv`
is derived from two authoritative external sources documented in
[`docs/DATA_SOURCES.md`](DATA_SOURCES.md):

| Feature | Source | Notes |
|---|---|---|
| `state` | DES APY `State_Name` | Stripped whitespace, title-cased |
| `district` | DES APY `District_Name` | Uppercased; district name reconciliation applied (see `ml/preprocessing/clean.py`) |
| `crop` | DES APY `Crop` mapped via `CROP_NAME_MAPPING` | Only 5 target crops retained: Rice (Paddy), Wheat, Sugarcane, Cotton, Maize |
| `season` | DES APY `Season` | Stripped whitespace |
| `area_ha` | DES APY `Area` (hectares) | Non-positive values dropped |
| `temperature_c` | Derived from `CLIMATIC_SEASONAL_TEMPERATURES` (state+season baseline) | **Not measured IMD temperature data** — documented approximation; no IMD temperature dataset was acquired in Prompt 01a |
| `rainfall_mm` | IMD `district_wise_rainfall_normal.csv` seasonal columns | Season-matched to Kharif (Jun–Sep), Rabi (Oct–Dec + Jan–Feb), Summer (Mar–May), Whole Year (ANNUAL) |
| `yield_tons_per_ha` | Derived as `Production (MT) / Area (ha)` | Target variable; outliers outside agronomic bounds filtered before training |
| `year` | DES APY `Crop_Year` | Integer year (`1997–2015`); retained for temporal evaluation only, not passed as a model feature |

### Processed Dataset Statistics

- **Source**: DES APY 1997–2015 × IMD district rainfall normals
- **Pipeline**: `ml/preprocessing/feature_engineering.py → run_pipeline()`
- **Rows**: 48,214 (9 columns including `year`)
- **Crops**: Cotton, Maize, Rice (Paddy), Sugarcane, Wheat
- **States**: 33 States/UTs (pan-India)
- **Yield range**: 0.059 – 159.954 MT/ha (reflects genuine Sugarcane high-tonnage range)

### Evaluation, Yield Plausibility & Weather Coverage

- **Random vs. temporal evaluation**: Random-split (`80/20`) and temporal-split (`train <= 2010`, `test 2011–2015`) results are recorded in `ml/evaluation/model_comparison.md`, `ml/evaluation/per_crop_metrics.md`, and `ml/evaluation/temporal_metrics.json`. Pooled R² is inflated by Sugarcane's scale; within-crop temporal skill is modest (`-0.10` to `0.58`), recent years are under-predicted, and random-split residual intervals are narrower than temporal residual spread.
- **Yield plausibility**: `ml/evaluation/yield_plausibility.md` flags `Cotton` (`Cotton(lint)`) yield units as suspect (possible lint/bales mismatch, 28.66% of rows > 2.0 t/ha) and notes no external reference was verified for any crop.
- **Runtime weather DB coverage**: `ml/data_ingestion/load_weather_db.py` loads 3,180 rows across 636 districts (skipping 5 unmatched rows), leaving 233 of 651 raw processed `(state, district)` pairs (231 of 649 after reconciliation) without a `WeatherData` row; predictions for missing districts fall back to `25.0 °C` / `500.0 mm` (`source="default_fallback"`).

---

## Deprecated: Legacy Synthetic Dataset (`crop_yield_generated.csv` Removed)

The legacy synthetic CSV (`ml/data/crop_yield_generated.csv`) was deleted under `DATA-06` (Decision D-04) after confirming no code or test reads it, and is not used for training (`ml/training/train.py` reads only `ml/data/processed/crop_yield_weather_processed.csv`). `generate_agricultural_data()` in `ml/training/train.py` is **deprecated from the production path** and retained **only** to generate in-memory test fixtures for `tests/test_data_ingestion.py`.

The synthetic generator produced 5,000 rows via a hand-written formula with
`np.random.seed(42)`, yielding an artificially high R²=0.9911. This metric
is not comparable to results on real data and is now superseded.

---

## Cleaning & Validation Transforms Applied

See `ml/preprocessing/clean.py` and `ml/preprocessing/validate.py` for full
details. Key documented transforms:

1. **Crop name mapping** — `Rice` → `Rice (Paddy)`, `Cotton(lint)` → `Cotton`
2. **Missing Production** — DROP (cannot compute yield target)
3. **Non-positive Area** — REJECT
4. **District name reconciliation** — `FIROZEPUR` → `FEROZEPUR`,
   `FAZILKA` → `FEROZEPUR` (bifurcated 2011, parent IMD station used), etc.
5. **Agronomic yield outlier filtering** — bounds per crop documented in
   `AGRONOMIC_YIELD_BOUNDS` (e.g. Rice: 0.1–8.0 MT/ha, Sugarcane: 5.0–160.0 MT/ha)
6. **Temperature approximation** — seasonal baseline + state thermal offset;
   this is a documented limitation, not a silent default.

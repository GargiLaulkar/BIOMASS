# Yield Plausibility and Unit Check

Raw DES source: `ml/data/raw/crop_yield_des/crop_production.csv`
Raw manifest: `ml/data/raw/crop_yield_des/manifest.json`

Source units: `Area` = hectares (ha); `Production` = Metric Tonnes (MT).
The raw manifest states: `Yield is derived mathematically as Production / Area (tonnes/ha).`
The raw crop label is `Cotton(lint)` and clean.py maps it to `Cotton`.
clean.py derives no unit conversion: it cleans values and filters outliers.
feature_engineering.py derives `yield_tons_per_ha = Production / Area` and rounds to 3 decimals.
There is no per-crop unit conversion.

| Crop | n | min | p1 | p5 | median | mean | p95 | p99 | max | rows above p99 | verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Cotton | 4312 | 0.059 | 0.125 | 0.231 | 1.367 | 1.564 | 3.766 | 4.814 | 6.000 | 44 | suspect: Production may be in a different cotton unit (possible lint/bales mismatch) |
| Maize | 13688 | 0.122 | 0.427 | 0.657 | 1.800 | 2.137 | 4.800 | 7.086 | 9.993 | 135 | cannot judge |
| Rice (Paddy) | 15018 | 0.100 | 0.321 | 0.600 | 1.942 | 1.981 | 3.631 | 4.474 | 6.746 | 149 | cannot judge |
| Sugarcane | 7326 | 5.000 | 6.737 | 17.886 | 54.707 | 57.649 | 105.681 | 127.498 | 159.954 | 74 | units consistent and plausible |
| Wheat | 7870 | 0.100 | 0.402 | 0.710 | 1.893 | 2.094 | 4.227 | 4.906 | 7.462 | 78 | cannot judge |

## Published reference check

- no verified reference found for Cotton, Maize, Rice (Paddy), Sugarcane, or Wheat.

## Cotton unit observation

- Raw cotton crop label: `Cotton(lint)`.
- Share of cotton rows with yield above 2.0 t/ha: 0.286642.
- Cotton median: 1.367 t/ha.
- If Production were in bales of 170 kg, median observation = 0.232 t/ha.

## OPEN ISSUE

A cotton unit defect is suspected because the raw file labels `Cotton(lint)` while the manifest says Production is Metric Tonnes.
The current data pipeline may be applying tonnes/ha directly without lint-bale conversion.
Proposed fix for a later task: identify the authoritative cotton unit, convert Production consistently, rerun feature_engineering, and retrain; this task makes no such change.

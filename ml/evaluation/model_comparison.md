# Model Comparison Report

## Data Source

**Training data**: Empirical DES APY crop production statistics (1997–2015) merged with IMD district rainfall normals.
**NOT synthetic** — `generate_agricultural_data()` was retired from the production path.

Trained on **38571** samples, evaluated on **9643** samples (80/20 split, random_state=42).

## Results

```
                 Model    MAE   RMSE  R2 Score
     Linear Regression 5.0215 9.5255    0.8201
         Random Forest 1.7813 5.7067    0.9354
Per-Crop Random Forest 1.7428 5.5115    0.9398
```

**Selected Model:** Per-Crop Random Forest (R² Score: 0.9398)

## Temporal split (DATA-04)

- Split: train years 1997–2010 (`n_train=37649`); test years 2011–2015 (`n_test=10565`).
- Test rows with (state, district) unseen in training: 0.027638.

| Candidate | Random MAE | Random RMSE | Random R2 | Temporal MAE | Temporal RMSE | Temporal R2 |
|---|---:|---:|---:|---:|---:|---:|
| Linear Regression | 5.021500 | 9.525500 | 0.820100 | 5.204791 | 9.968388 | 0.811556 |
| Random Forest | 1.781300 | 5.706700 | 0.935400 | 2.250796 | 7.064384 | 0.905358 |
| Per-Crop Random Forest | 1.742800 | 5.511500 | 0.939800 | 2.241266 | 6.922536 | 0.909121 |

- Naive per-crop training mean baseline: MAE=3.896753, RMSE=10.609131, R2=0.786552.
- Selected algorithm sensitivity without 2015: MAE=2.245998, RMSE=6.949683, R2=0.908651 (n_test=10383, years 2011–2014).

### Per-crop residual interval comparison

- Cotton: temporal width 2.014834 t/ha; random width 1.691489 t/ha; temporal interval is wider by 1.191x (temporal q10=-0.477829, q90=1.537005).
- Maize: temporal width 2.231196 t/ha; random width 1.730736 t/ha; temporal interval is wider by 1.289x (temporal q10=-0.398392, q90=1.832804).
- Rice (Paddy): temporal width 1.241566 t/ha; random width 1.059513 t/ha; temporal interval is wider by 1.172x (temporal q10=-0.199933, q90=1.041633).
- Sugarcane: temporal width 31.011773 t/ha; random width 27.711514 t/ha; temporal interval is wider by 1.119x (temporal q10=-11.340840, q90=19.670933).
- Wheat: temporal width 1.308650 t/ha; random width 1.033710 t/ha; temporal interval is wider by 1.266x (temporal q10=-0.287788, q90=1.020861).

Recommendation: random-split residual intervals are too narrow for crops marked wider under temporal validation.

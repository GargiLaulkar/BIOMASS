# Model Comparison Report

## Data Source

**Training data**: Empirical DES APY crop production statistics (1997–2015) merged with IMD district rainfall normals.
**NOT synthetic** — `generate_agricultural_data()` was retired from the production path.

Trained on **38571** samples, evaluated on **9643** samples (80/20 split, random_state=42).

## Results

```
            Model    MAE   RMSE  R2 Score
Linear Regression 5.0215 9.5255    0.8201
    Random Forest 1.7821 5.7075    0.9354
          XGBoost 1.8917 5.5328    0.9393
```

**Selected Model:** XGBoost (R² Score: 0.9393)

## Temporal split (DATA-04)

- Split: train years 1997–2010 (`n_train=37649`); test years 2011–2015 (`n_test=10565`).
- Test rows with (state, district) unseen in training: 0.027638.

| Candidate | Random MAE | Random RMSE | Random R2 | Temporal MAE | Temporal RMSE | Temporal R2 |
|---|---:|---:|---:|---:|---:|---:|
| Linear Regression | 5.021500 | 9.525500 | 0.820100 | 5.204791 | 9.968388 | 0.811556 |
| Random Forest | 1.782100 | 5.707500 | 0.935400 | 2.251977 | 7.062927 | 0.905397 |
| XGBoost | 1.891700 | 5.532800 | 0.939300 | 2.347282 | 6.862457 | 0.910692 |

- Naive per-crop training mean baseline: MAE=3.896753, RMSE=10.609131, R2=0.786552.
- Selected algorithm sensitivity without 2015: MAE=2.353689, RMSE=6.895378, R2=0.910073 (n_test=10383, years 2011–2014).

### Per-crop residual interval comparison

- Cotton: temporal width 2.125499 t/ha; random width 2.029969 t/ha; temporal interval is wider by 1.047x (temporal q10=-0.626893, q90=1.498606).
- Maize: temporal width 2.634762 t/ha; random width 1.969989 t/ha; temporal interval is wider by 1.337x (temporal q10=-0.492290, q90=2.142471).
- Rice (Paddy): temporal width 1.554756 t/ha; random width 1.473013 t/ha; temporal interval is wider by 1.055x (temporal q10=-0.376169, q90=1.178588).
- Sugarcane: temporal width 32.999510 t/ha; random width 29.093719 t/ha; temporal interval is wider by 1.134x (temporal q10=-12.878277, q90=20.121234).
- Wheat: temporal width 1.559427 t/ha; random width 1.379076 t/ha; temporal interval is wider by 1.131x (temporal q10=-0.460668, q90=1.098759).

Recommendation: random-split residual intervals are too narrow for crops marked wider under temporal validation.

# Per-Crop Temporal Metrics

| Crop | n_test | MAE | RMSE | R2 | Mean actual | Bias | Baseline MAE | Baseline RMSE | Baseline R2 | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Cotton | 884 | 0.701246 | 1.194797 | -0.098165 | 1.944831 | 0.379249 | 0.985849 | 1.236518 | -0.176196 | sufficient |
| Maize | 3288 | 0.906917 | 1.378970 | 0.192990 | 2.625519 | 0.629005 | 1.132981 | 1.664429 | -0.175709 | sufficient |
| Rice (Paddy) | 3316 | 0.609964 | 0.816398 | 0.204052 | 2.296647 | 0.404289 | 0.778266 | 1.000490 | -0.195383 | sufficient |
| Sugarcane | 1520 | 12.049017 | 17.896750 | 0.577607 | 60.567052 | 3.173426 | 21.420096 | 27.782047 | -0.017880 | sufficient |
| Wheat | 1557 | 0.552371 | 0.789365 | 0.514498 | 2.344482 | 0.311531 | 0.920479 | 1.174999 | -0.075747 | sufficient |

## Plain-language reading

- **Cotton:** model is better than baseline by 28.87% MAE.
- **Maize:** model is better than baseline by 19.95% MAE.
- **Rice (Paddy):** model is better than baseline by 21.63% MAE.
- **Sugarcane:** model is better than baseline by 43.75% MAE.
- **Wheat:** model is better than baseline by 39.99% MAE.

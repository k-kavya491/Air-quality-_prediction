# AirSense — Milestone 2 Day 2 Final Evaluation Addendum

## Model evaluation
Existing evaluation uses 71 historical test sequences. Values below are AQI-unit MAE from the previously recorded overall evaluation, not newly computed by this script.

| Model | 1h MAE | 3h MAE | 6h MAE | 24h MAE |
|---|---:|---:|---:|---:|
| Original LSTM | 45.516 | 44.198 | 41.569 | 35.219 |
| GRU | 18.026 | 17.742 | 17.988 | 38.178 |
| Scaled LSTM | 28.228 | 31.002 | 28.373 | 39.604 |
| Persistence | 1.877 | 4.550 | 8.570 | 34.012 |

Persistence has the lowest aggregate MAE at all four horizons. Target scaling improved LSTM MAE at 1h, 3h, and 6h, but worsened 24h MAE. It did not outperform persistence.

## City-wise 1-hour best MAE (from existing evaluation CSV)
| City | Best model | MAE | Test sequences |
|---|---|---:|---:|
| visakhapatnam | Persistence | 1.691 | 13 |
| hyderabad | Persistence | 0.627 | 13 |
| delhi | Persistence | 4.469 | 13 |
| mumbai | Persistence | 0.344 | 13 |
| chennai | Not evaluated | — | — |
| bengaluru | Persistence | 0.019 | 6 |
| kolkata | Persistence | 3.111 | 13 |

## Limitations and decision
- Chennai has zero eligible test sequences; Bengaluru has only six. City-level results are exploratory and small-sample.
- The six model input features include estimated AQI and weather, but not individual pollutant or historical traffic variables.
- Forecasts use historical processed data and provisional estimated AQI; they are experimental, not validated live health forecasts.
- Do not replace working models/API solely based on exploratory comparisons. Keep persistence as the short-term reference baseline.
- Selecting models after repeated examination of the same test set can bias results; confirm future changes on new holdout data.

Source: `backend/data/evaluation/city_model_metrics.csv` (when present).

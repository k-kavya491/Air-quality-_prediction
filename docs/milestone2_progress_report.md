# AirSense — Milestone 2 Progress Report

**Project:** AirSense — AI-Powered Air Quality Prediction and Smart Mobility  
**Stack:** React · TypeScript · FastAPI · PostgreSQL · InfluxDB · TensorFlow · PyKrige  
**Period:** Milestone 2 (Days 1–3)

---

## Day 1 — Dataset Analysis and Preprocessing

### What was done

Reviewed all historical environmental data collected during Milestone 1 by the AirSense scheduler across 7 Indian cities: Visakhapatnam, Hyderabad, Delhi, Mumbai, Chennai, Bengaluru, and Kolkata.

**Dataset structure understood:**
- Source files: `data/processed/{city}_model_dataset.csv` (one per city)
- Columns: timestamp (UTC), pm25, pm10, no2, o3, co, temperature_c, humidity_percent, pressure_hpa, wind_speed_kmh, precipitation_mm, aqi_extended_estimate, aqi_training_eligible, aqi_long_gap_flag
- AQI values derived from WAQI readings and PM2.5/PM10 breakpoints where direct readings were unavailable

**Data quality checks performed (`analyze_dataset.py`):**
- Invalid/unparseable timestamps: 0 across all cities
- Duplicate timestamps: 0 after hourly resampling
- Missing values identified per column per city — pollutant columns (PM2.5, PM10, NO2, O3, CO) have partial coverage; weather fields near-complete
- Negative and out-of-range measurements flagged and excluded from training sequences
- Rows with `aqi_training_eligible = False` or `aqi_long_gap_flag = True` excluded

**Exploratory Data Analysis:**
- Per-city AQI time-series plots → `data/eda/{city}_aqi_trend.png`
- Per-city correlation heatmaps → `data/eda/{city}_correlation.png`
- Per-city descriptive statistics → `data/eda/{city}_statistics.csv`
- Pearson correlations (AQI vs all features) → `data/evaluation/day1_correlations.csv`
- Summary charts → `data/graphs/` (average AQI by city, historical trends, feature correlations)

**Key correlation findings:**
- PM2.5 and PM10 have the strongest positive correlations with AQI (r = 0.59–0.79)
- Humidity consistently negatively correlated (r = −0.05 to −0.57)
- Delhi and Kolkata show high-AQI periods (200–300+); Mumbai and Bengaluru more stable

**Preprocessing pipeline (`prepare_training_sequences.py`):**
- Sorted chronologically, resampled to strict 1-hour frequency
- Sliding window sequences: 24-hour lookback, targets at +1h, +3h, +6h, +24h
- Sequences dropped if any input or target value is NaN or ineligible
- Chronological 70/15/15 split with 48-hour guard gap between splits to prevent leakage
- Z-score normalisation fitted on training set only

**Final feature set (6 features):**

| Feature | Rationale |
|---|---|
| aqi_extended_estimate | Direct prediction target; strongest lag feature |
| temperature_c | Affects atmospheric dispersion |
| humidity_percent | Negatively correlated with AQI |
| pressure_hpa | Influences inversion layers |
| wind_speed_kmh | Dilution and transport of pollutants |
| precipitation_mm | Wet deposition; strong AQI reduction |

**Training dataset sizes:**

| Split | Sequences | Shape |
|---|---|---|
| Training | 916 | (916, 24, 6) |
| Validation | 67 | (67, 24, 6) |
| Test | 71 | (71, 24, 6) |

**Outputs:** `data/ml_ready/X_*.npy`, `data/ml_ready/y_*.npy`, `data/ml_ready/feature_scaler.npz`

---

## Day 2 — LSTM and GRU Model Development

### What was done

Designed, trained, and evaluated two recurrent neural network architectures for multi-horizon AQI forecasting.

**Model architectures (identical structure, different recurrent layer type):**

```
Input(24, 6)
→ LSTM/GRU(64, return_sequences=True)
→ Dropout(0.2)
→ LSTM/GRU(32)
→ Dropout(0.2)
→ Dense(32, relu)
→ Dense(4)          ← outputs AQI at +1h, +3h, +6h, +24h
```

**Training configuration:**
- Loss: MSE, Optimizer: Adam (lr=0.001), Batch: 16, Max epochs: 50
- Early stopping: patience=7, restore best weights, monitor val_loss
- Shuffle=False (preserves time order)

**Training results:**

| Model | Epochs Trained | Best Epoch | Best Val Loss | Best Val MAE |
|---|---|---|---|---|
| LSTM | 35 | 28 | 14,469 | 72.64 |
| GRU | 50 | 46 | 264.87 | 11.34 |

The LSTM plateaued early; the GRU converged steadily with training and validation loss tracking together.

**Learning curve plots** → `data/evaluation/plots/training_curves_{lstm,gru}.png` and `training_curves_comparison.png`

**Test set evaluation (`data/evaluation/model_metrics.csv`):**

| Model | 1h MAE | 3h MAE | 6h MAE | 24h MAE |
|---|---|---|---|---|
| **Persistence** | **1.88** | **4.55** | **8.57** | 34.01 |
| GRU | 18.03 | 17.74 | 17.99 | 38.18 |
| LSTM | 45.52 | 44.20 | 41.57 | 35.22 |

**Key finding:** Persistence baseline (last observed AQI propagated forward) outperforms both neural networks at 1h, 3h, 6h horizons. This reflects strong AQI autocorrelation at short horizons. GRU is competitive at 24h.

**Prediction comparison plots** → `data/evaluation/plots/prediction_{1,3,6,24}h.png`

**City-level breakdown** → `data/evaluation/city_model_metrics.csv`
- GRU performs well for Visakhapatnam, Mumbai, Bengaluru, Kolkata (short-term)
- Both models struggle for Delhi due to high AQI variance and limited test sequences

**Live forecast API (`GET /api/forecast/{city}`):**
- Attempts live InfluxDB data first (last 72 hours, validated 24-hour window)
- Falls back to historical processed CSV if live data insufficient
- Returns `data_source: "live"` or `"historical_dataset"` so the frontend can show the appropriate badge
- LSTM, GRU, and persistence baseline served side-by-side

**Saved artifacts:**
- `models/lstm_model.keras`, `models/gru_model.keras`
- `models/lstm_history.json`, `models/gru_history.json`
- `data/ml_ready/feature_scaler.npz`
- `data/evaluation/model_metrics.csv`, `city_model_metrics.csv`, `actual_vs_predicted.csv`

---

## Day 3 — Spatial Interpolation and Localized AQI Estimation

### What was done

Implemented two spatial interpolation algorithms to estimate AQI at any geographic location, including areas without direct monitoring stations.

**Data sources reused:** WAQI (AQI readings) + OpenAQ (pollutant concentrations) — same providers as Milestone 1, fetched live with 10-minute caching.

**Algorithm 1 — Inverse Distance Weighting (IDW):**
```
estimate = Σ(wᵢ · vᵢ) / Σ(wᵢ)   where wᵢ = 1 / dᵢ²
```
- Distance power p=2 (standard)
- Exact match if station within 0.05 km
- Stations beyond 100 km excluded
- Always produces a result with ≥1 station
- Fast, no distributional assumptions

**Algorithm 2 — Ordinary Kriging:**
- Exponential variogram model: γ(h) = c₀ + c₁·(1 − exp(−h/a))
- Produces estimate + variance σ² (uncertainty measure)
- Requires ≥3 non-collinear stations; falls back to IDW otherwise
- More accurate for uneven station distributions

**Coverage detection:** A query point is "covered" when ≥2 stations lie within 50 km. Uncovered points still return an estimate with a warning.

**New API endpoints:**

| Endpoint | Description |
|---|---|
| `GET /api/air-quality/interpolated?lat=&lon=&method=` | Single-point IDW or Kriging estimate |
| `GET /api/air-quality/compare-methods?lat=&lon=&reference_aqi=` | Both methods side-by-side with optional error calculation |
| `GET /api/air-quality/heatmap/{city}?method=` | 10×10 interpolated grid over city bounding box |

**Dashboard changes:**
- Station markers colour-coded by AQI category (green → yellow → orange → red → purple → dark red) with legend
- Semi-transparent heatmap grid overlay on the city map
- Interpolated point marker at selected location
- New "Localized AQI Estimation" section with: method selector, stat cards, comparison table, heatmap map

**Tests:** 24 new unit tests covering IDW weighting, Kriging fallback, coverage flag, comparison error calculation, heatmap grid dimensions — all passing.

---

## Overall Test Results

```
67 tests passed (0 failed)
```

| Test file | Tests | Coverage |
|---|---|---|
| test_users.py | 13 | User registration, login, profile, thresholds |
| test_environment_failures.py | 2 | Provider failure resilience |
| test_environmental_cleaner.py | 2 | Data cleaning and validation |
| test_forecast_service.py | 18 | Live window fetching, field mapping, unit conversion |
| test_forecast_api.py | 8 | Forecast endpoint live/historical/error paths |
| test_interpolation.py | 24 | IDW, Kriging, comparison, heatmap grid |

---

## New Files Created

| File | Purpose |
|---|---|
| `backend/services/interpolation.py` | IDW, Kriging, comparison, heatmap grid engine |
| `backend/services/forecast_service.py` | Live InfluxDB window retrieval for forecasting |
| `backend/api/interpolation.py` | 3 spatial interpolation endpoints |
| `backend/api/forecast.py` | Live + historical forecast endpoint |
| `backend/schemas/interpolation.py` | Pydantic response models for interpolation |
| `backend/tests/test_interpolation.py` | 24 interpolation unit tests |
| `backend/tests/test_forecast_service.py` | 18 forecast service unit tests |
| `backend/tests/test_forecast_api.py` | 8 forecast API tests |
| `backend/plot_training_curves.py` | Generates learning curve plots from history JSON |
| `backend/docs/ml_preprocessing_and_model_report.md` | Full Day 1–2 ML documentation |
| `frontend/src/components/InterpolationPanel.tsx` | Full interpolation UI panel |
| `docs/day3_spatial_interpolation.md` | Day 3 technical documentation |
| `docs/milestone2_progress_report.md` | This document |

## Modified Files

| File | Change |
|---|---|
| `backend/main.py` | Added forecast + interpolation routers |
| `backend/check_live_forecast_readiness.py` | Added model compatibility verification |
| `frontend/src/components/PollutionMap.tsx` | AQI colours, heatmap rectangles, legend |
| `frontend/src/components/PredictionsTable.tsx` | Live/historical badge, shared Axios instance |
| `frontend/src/pages/Dashboard.tsx` | Added InterpolationPanel section |
| `frontend/src/services/api.ts` | Added forecast + interpolation types and calls |

---

## Known Limitations

- Neural network models (LSTM, GRU) are outperformed by persistence at 1–6h horizons; more training data and per-city models would improve this
- Kriging falls back to IDW for most city queries because WAQI + OpenAQ return only 1–3 stations per request
- Live forecast data depends on the scheduler having run recently; if InfluxDB has no recent readings the system falls back to the historical CSV
- Spatial interpolation estimates are only as accurate as the available station density

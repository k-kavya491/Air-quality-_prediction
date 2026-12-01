# AirSense Day 5 — FastAPI Prediction Service, Integration and Testing

## Overview

Day 5 completes Milestone 2 by wiring the trained LSTM and GRU forecasting
models into a fully tested FastAPI prediction service. It adds health impact
classifications, prediction uncertainty intervals, a weekly retraining
workflow, model version management, and comprehensive end-to-end testing.

---

## 1. Architecture

```
Client
  │
  ├── GET  /api/forecast/{city}         ← Forecast API
  ├── GET  /api/air-quality/interpolated ← Spatial interpolation
  ├── POST /api/route/pollution-estimate ← Route pollution
  ├── GET  /api/admin/registry           ← Model registry
  └── POST /api/admin/retrain            ← Retraining trigger
        │
        ▼
api/forecast.py
  ├── services/forecast_service.py    ← InfluxDB live window
  ├── services/health_advice.py       ← EPA AQI classifications   [NEW Day 5]
  ├── services/prediction_uncertainty.py ← 90% prediction intervals [NEW Day 5]
  ├── models/lstm_model.keras         ← Trained LSTM
  └── models/gru_model.keras          ← Trained GRU

services/retraining_workflow.py       ← Weekly retrain pipeline   [NEW Day 5]
services/model_registry.py            ← Version management        [NEW Day 5]
api/admin.py                          ← Admin endpoints           [NEW Day 5]
```

---

## 2. Model Architecture

### LSTM
```
Input  → (24 timesteps, 6 features)
LSTM(64, return_sequences=True) → Dropout(0.2)
LSTM(32)                        → Dropout(0.2)
Dense(32, relu)
Dense(4)   ← outputs for horizons [1, 3, 6, 24] hours
```

### GRU
```
Input  → (24 timesteps, 6 features)
GRU(64, return_sequences=True) → Dropout(0.2)
GRU(32)                        → Dropout(0.2)
Dense(32, relu)
Dense(4)   ← outputs for horizons [1, 3, 6, 24] hours
```

Both use Adam(lr=0.001), MSE loss, EarlyStopping(patience=7).

### Input Features (in training order)
| Feature | Source | Unit |
|---|---|---|
| `aqi_extended_estimate` | WAQI / OpenAQ derived | AQI (0–500) |
| `temperature_c` | OpenWeatherMap | °C |
| `humidity_percent` | OpenWeatherMap | % |
| `pressure_hpa` | OpenWeatherMap | hPa |
| `wind_speed_kmh` | OpenWeatherMap | km/h (converted from m/s) |
| `precipitation_mm` | OpenWeatherMap | mm |

---

## 3. Dataset Preparation

### Source Data
- 7 Indian cities: Visakhapatnam, Hyderabad, Delhi, Mumbai, Chennai, Bengaluru, Kolkata
- AQI from WAQI + derived from OpenAQ PM2.5/PM10 (US EPA formula)
- Weather from OpenWeatherMap
- Stored hourly in InfluxDB; exported to CSV per city

### Quality Filtering
- Rows with missing required fields dropped
- AQI gaps ≤ 2 hours forward-filled
- AQI clipped to [0, 500]
- Hours with AQI long-gap flag excluded from training
- Requires `aqi_training_eligible = True`

### Split (chronological, no shuffling)
- Train: 70% of sequences
- Validation: 15%
- Test: 15%
- 71 total sequences used for final training

### Sequences
- Lookback window: 24 consecutive hours
- Each sequence produces 4 target values (AQI at +1h, +3h, +6h, +24h)
- Sequences are overlapping (stride=1)

---

## 4. Evaluation Metrics

### Overall test set (all cities pooled)

| Model | 1h MAE | 3h MAE | 6h MAE | 24h MAE |
|---|---|---|---|---|
| LSTM (original) | 45.52 | 44.20 | 41.57 | 35.22 |
| GRU | 18.03 | 17.74 | 17.99 | 38.18 |
| **Persistence** | **1.88** | **4.55** | **8.57** | **34.01** |

### Visakhapatnam city-specific (13 test sequences)

| Model | 1h MAE | 3h MAE | 6h MAE | 24h MAE |
|---|---|---|---|---|
| Persistence | 1.69 | 4.41 | 8.43 | 23.26 |
| GRU | 11.75 | — | — | — |
| Original LSTM | 33.24 | 29.50 | 23.74 | 41.88 |

**Key finding:** Persistence baseline dominates at 1–6 hour horizons. At
24 hours, GRU (38.18 MAE) is comparable to Persistence (34.01 MAE). Neural
models need more training data or ensemble methods to outperform persistence.
The forecast service returns all three so users can compare.

---

## 5. Forecast API

### Endpoint
```
GET /api/forecast/{city}
```

**Supported cities:** visakhapatnam, hyderabad, delhi, mumbai, chennai, bengaluru, kolkata

### Response Structure
```json
{
  "city": "visakhapatnam",
  "status": "experimental",
  "data_source": "live",
  "last_observation": "2026-11-26T08:00:00+00:00",
  "latest_estimated_aqi": 85.0,
  "forecasts": [
    {
      "horizon_hours": 1,
      "lstm": 86.5,
      "gru": 84.2,
      "persistence": 85.0,
      "health_advice": {
        "category": "Moderate",
        "color": "#eab308",
        "health_message": "Air quality is acceptable...",
        "sensitive_message": "Active children and adults should limit...",
        "recommended_actions": ["Sensitive groups should reduce..."],
        "outdoor_activity": "moderate",
        "is_unhealthy_for_all": false
      },
      "prediction_interval": {
        "predicted": 84.2,
        "lower_90": 74.2,
        "upper_90": 94.2,
        "method": "heuristic",
        "coverage_level": 0.9
      }
    },
    ...
  ],
  "warning": "These are experimental forecasts..."
}
```

### Data Source Logic
1. Query InfluxDB for the last 72 h of environmental readings
2. Find the most recent valid 24-consecutive-hour window
3. If found → run LSTM + GRU inference, return `data_source="live"`
4. If not found → load city CSV, find valid historical window, return `data_source="historical_dataset"`

---

## 6. Health Impact Classifications (Task 7)

Implemented in `services/health_advice.py` using the US EPA AQI standard.

| AQI Range | Category | Outdoor Activity | Unhealthy for All |
|---|---|---|---|
| 0–50 | Good | Unrestricted | No |
| 51–100 | Moderate | Moderate | No |
| 101–150 | Unhealthy for Sensitive Groups | Limit | No |
| 151–200 | Unhealthy | Avoid | Yes |
| 201–300 | Very Unhealthy | Avoid | Yes |
| 301–500 | Hazardous | Avoid | Yes |

Each category returns:
- `health_message` — general public guidance
- `sensitive_message` — guidance for asthma/elderly/children
- `recommended_actions` — list of specific actions
- `outdoor_activity` — `unrestricted | moderate | limit | avoid`
- `is_unhealthy_for_all` — boolean flag for alert systems

---

## 7. Prediction Uncertainty (Task 8)

Implemented in `services/prediction_uncertainty.py`.

**Method:** Empirical 90% prediction intervals from historical residuals.

For each forecast horizon h:
1. Load `data/evaluation/actual_vs_predicted.csv`
2. Compute residuals: `residual = actual - predicted`
3. Lower bound: 5th percentile of residuals
4. Upper bound: 95th percentile of residuals

**Fallback (heuristic)** when fewer than 10 test residuals are available:

| Horizon | Uncertainty fraction |
|---|---|
| 1h | ±10% of predicted AQI |
| 3h | ±15% |
| 6h | ±20% |
| 24h | ±35% |

The fallback ensures the API always returns intervals even without
sufficient historical evaluation data.

---

## 8. Spatial Interpolation Integration (Task 9)

The existing IDW and Kriging service (`services/interpolation.py`) is fully
integrated with the prediction service:

- `/api/air-quality/interpolated` — single-point IDW or Kriging estimate
- `/api/air-quality/compare-methods` — both methods at one location
- `/api/air-quality/heatmap/{city}` — 10×10 grid over city bounding box
- Route pollution uses IDW per segment via `_aqi_at_point()`

---

## 9. Route Pollution Integration (Task 10)

The route pollution estimator (`services/route_pollution.py`) is fully
integrated. It uses `_aqi_at_point()` which calls `get_current_air_quality()`
and then `idw_estimate()` from the interpolation service.

The Day 4 place-name input (`from_place`, `to_place`) geocodes via Nominatim
before fetching TomTom routes, so the full pipeline is:

```
Place name → Nominatim geocode → TomTom routing → Segment sampling
  → Concurrent IDW AQI per segment → Exposure calculation → Ranked comparison
```

---

## 10. Weekly Retraining Workflow (Task 11)

Implemented in `services/retraining_workflow.py`.

### 8-Step Pipeline

1. **Collect** — Query InfluxDB for the last 7 days of environmental readings
2. **Merge** — Append to existing city CSV, deduplicate by timestamp
3. **Clean** — Forward-fill gaps ≤2h, clip AQI [0,500], drop rows with NaN
4. **Build sequences** — Overlapping 24h lookback windows, 4 target horizons
5. **Train** — Retrain GRU and LSTM from scratch (EarlyStopping, patience=7)
6. **Evaluate** — MAE and RMSE per horizon on held-out test sequences
7. **Register** — Add candidate to `models/registry.json`
8. **Promote** — Auto-promote if promotion criteria are met

### Triggering
```bash
# CLI
python -m services.retraining_workflow visakhapatnam

# API (dry run first)
POST /api/admin/retrain
{"city": "visakhapatnam", "dry_run": true}

# Full retrain
POST /api/admin/retrain
{"city": "visakhapatnam", "force_promote": false}
```

---

## 11. Model Version Management (Task 12)

Implemented in `services/model_registry.py`. State stored in `models/registry.json`.

### Promotion Criteria
| Criterion | Threshold |
|---|---|
| GRU 1-hour MAE | ≤ 25.0 |
| GRU 24-hour MAE | ≤ 50.0 |
| Improvement over production | ≥ 2% (1-hour MAE) |

### API Endpoints
| Endpoint | Purpose |
|---|---|
| `GET /api/admin/registry` | Full version history |
| `GET /api/admin/registry/current` | Current production version |
| `GET /api/admin/registry/{version}/evaluate` | Check if version meets criteria |
| `POST /api/admin/promote/{version}` | Promote a version (force=true to bypass criteria) |

### Workflow
1. `run_retraining()` trains a new model and calls `register_candidate()`
2. `evaluate_candidate()` checks all 3 criteria
3. `promote()` copies model files to production paths if eligible
4. The forecast API always uses the files at `models/lstm_model.keras` and `models/gru_model.keras`

---

## 12. All API Endpoints

| Method | Path | Day | Purpose |
|---|---|---|---|
| GET | `/api/health` | 1 | Service health |
| GET | `/api/health/db` | 1 | Database health |
| POST | `/api/users/register` | 1 | Register user |
| POST | `/api/users/login` | 1 | Login |
| GET/PUT | `/api/users/{id}` | 1 | User profile |
| GET/PUT | `/api/users/{id}/profile` | 1 | Health sensitivity |
| PUT | `/api/users/{id}/password` | 1 | Password change |
| POST | `/api/location` | 1 | Submit location |
| GET | `/api/location/{id}/latest` | 1 | Latest location |
| GET | `/api/air-quality/current` | 1 | Live AQI |
| GET | `/api/environmental/current` | 1 | AQI + weather + traffic |
| GET | `/api/dashboard/cities` | 1 | City list |
| GET | `/api/dashboard/overview` | 1 | City AQI overview |
| GET | `/api/air-quality/interpolated` | 3 | IDW/Kriging AQI |
| GET | `/api/air-quality/compare-methods` | 3 | IDW vs Kriging |
| GET | `/api/air-quality/heatmap/{city}` | 3 | City AQI grid |
| GET | `/api/forecast/{city}` | 2+5 | LSTM/GRU/Persistence forecasts + health + uncertainty |
| GET | `/api/route/geocode` | 4 | Place → coordinates |
| POST | `/api/route/pollution-estimate` | 4 | Multi-route pollution |
| GET | `/api/admin/registry` | 5 | Model version registry |
| GET | `/api/admin/registry/current` | 5 | Current production version |
| GET | `/api/admin/registry/{v}/evaluate` | 5 | Evaluate candidate |
| POST | `/api/admin/promote/{v}` | 5 | Promote model version |
| POST | `/api/admin/retrain` | 5 | Trigger retraining |

---

## 13. Test Evidence (Tasks 13 and 14)

### Full suite: 223 passed, 0 failed

| Test file | Tests | Coverage |
|---|---|---|
| test_users.py | 14 | Registration, login, profile, auth |
| test_interpolation.py | 15 | IDW, Kriging, heatmap, coverage |
| test_forecast_service.py | 15 | Live window retrieval, feature conversion |
| test_forecast_api.py | 7 | Forecast endpoint, all 7 cities |
| test_environment_failures.py | 11 | Error handling |
| test_environmental_cleaner.py | 7 | Data cleaning |
| test_route_pollution.py | 17 | Segmentation, exposure calculation |
| test_route_pollution_scenarios.py | 31 | 11 city-pair scenarios |
| test_geocoding.py | 17 | Nominatim geocoding |
| **test_health_advice.py** | **19** | **EPA AQI classification** |
| **test_prediction_uncertainty.py** | **13** | **90% prediction intervals** |
| **test_model_registry.py** | **17** | **Version management and promotion** |
| **test_end_to_end.py** | **21** | **Full pipeline integration** |

### End-to-end test scenarios (test_end_to_end.py)
- Forecast includes `health_advice` block on all 4 horizons
- Forecast includes `prediction_interval` with valid lower/upper bounds
- Forecast response structure complete (all required keys)
- All 7 cities return HTTP 200 for forecast endpoint
- Spatial interpolation returns IDW estimate
- Compare-methods returns both IDW and Kriging
- Route with place names returns 200, comparison list, and recommendation
- Route segments have AQI > 0 and exposure > 0
- Environmental endpoint returns combined data
- Dashboard returns all 7 cities
- Admin registry endpoints return 200
- Retrain with unsupported city returns 404

---

## 14. Known Limitations

| Limitation | Detail |
|---|---|
| Persistence outperforms neural models | At 1–6h horizons, persistence (copy last reading) beats LSTM and GRU. More training data, ensemble methods, or fine-tuning per city would help. |
| Uncertainty intervals are heuristic | Until sufficient test residuals are collected from live predictions, the intervals use ±10–35% fractions rather than empirical percentiles. |
| Retraining is synchronous | The `/api/admin/retrain` endpoint blocks until training completes (minutes to hours). Production deployment should use a background task queue. |
| Live data dependency | The forecast prefers live InfluxDB data but falls back to historical CSV. If neither is available, it returns HTTP 503. |
| 7 cities only | The model is trained on a single pooled scaler. Per-city scalers and models would improve accuracy. |
| No authentication on admin endpoints | The `/api/admin/` routes have no access control. Add API key or OAuth before production use. |

---

## 15. Source Files Delivered (Milestone 2)

### New in Day 5
| File | Purpose |
|---|---|
| `services/health_advice.py` | EPA AQI health classifications |
| `services/prediction_uncertainty.py` | 90% prediction interval estimation |
| `services/model_registry.py` | Model version management and promotion |
| `services/retraining_workflow.py` | Weekly retraining pipeline |
| `api/admin.py` | Admin retraining and registry endpoints |
| `tests/test_health_advice.py` | 19 health classification tests |
| `tests/test_prediction_uncertainty.py` | 13 uncertainty interval tests |
| `tests/test_model_registry.py` | 17 version management tests |
| `tests/test_end_to_end.py` | 21 end-to-end pipeline tests |

### Trained Model Files
| File | Description |
|---|---|
| `models/lstm_model.keras` | Trained LSTM (35 epochs, val_loss=14908) |
| `models/gru_model.keras` | Trained GRU (50 epochs, val_loss=278.6) |
| `data/ml_ready/feature_scaler.npz` | Feature normalisation scaler |
| `data/ml_ready/X_train.npy` etc. | Pre-split training/val/test arrays |
| `data/processed/*.csv` | City model datasets (7 cities) |
| `data/evaluation/model_metrics.csv` | MAE/RMSE per model and horizon |
| `data/evaluation/city_model_metrics.csv` | City-specific evaluation |
| `data/evaluation/actual_vs_predicted.csv` | Predictions vs actuals |
| `models/experiments/` | Experiment history (training curves, histories) |

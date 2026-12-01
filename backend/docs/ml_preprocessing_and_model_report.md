# AirSense Milestone 2 — ML Preprocessing and Model Report

**Day 1: Dataset Analysis and Preprocessing**
**Day 2: LSTM and GRU Model Development**

---

## 1. Dataset Overview

### Source data

Historical environmental readings were collected during Milestone 1 using the AirSense scheduler, which polls WAQI (AQI), OpenAQ (pollutants), OpenWeatherMap (weather) and TomTom (traffic) every 30–60 minutes for 7 Indian cities.

| City | Center coordinates |
|---|---|
| Visakhapatnam | 17.6868, 83.2185 |
| Hyderabad | 17.3850, 78.4867 |
| Delhi | 28.6139, 77.2090 |
| Mumbai | 19.0760, 72.8777 |
| Chennai | 13.0827, 80.2707 |
| Bengaluru | 12.9716, 77.5946 |
| Kolkata | 22.5726, 88.3639 |

### Processed dataset structure

Each city has one file: `data/processed/{city}_model_dataset.csv`

Columns: `timestamp`, `pm25`, `pm10`, `no2`, `o3`, `co`, `temperature_c`, `humidity_percent`, `pressure_hpa`, `wind_speed_kmh`, `precipitation_mm`, `aqi_extended_estimate`, `aqi_training_eligible`, `aqi_long_gap_flag`

- `timestamp`: UTC ISO-8601, hourly resolution
- `aqi_extended_estimate`: hourly AQI estimate derived from WAQI readings and PM2.5/PM10 breakpoints where direct readings were unavailable
- `aqi_training_eligible`: True when the AQI estimate meets quality criteria (not interpolated across a gap longer than the threshold)
- `aqi_long_gap_flag`: True when the estimate was derived by bridging a long gap; these rows are excluded from training sequences

Measurement units:

| Feature | Unit |
|---|---|
| pm25, pm10 | µg/m³ |
| no2, o3 | µg/m³ |
| co | mg/m³ |
| temperature_c | °C |
| humidity_percent | % |
| pressure_hpa | hPa |
| wind_speed_kmh | km/h |
| precipitation_mm | mm |
| aqi_extended_estimate | AQI (0–500) |

---

## 2. Data Quality Findings

Findings from `analyze_dataset.py`; full statistics in `data/eda/{city}_statistics.csv`.

### Missing values

Pollutant columns (PM2.5, PM10, NO2, O3, CO) have partial coverage — OpenAQ sensors are not present at every city-hour. Weather fields (temperature, humidity, pressure, wind speed) have near-complete coverage from OpenWeatherMap. `aqi_extended_estimate` has gaps corresponding to `aqi_long_gap_flag = True` rows.

### Timestamps

- All timestamps were parsed as UTC and sorted chronologically.
- Invalid (unparseable) timestamps: 0 across all cities after processing.
- Duplicate timestamps: 0 after the hourly resampling step in `prepare_training_sequences.py`.

### Invalid measurements

- Negative values in pollutant columns were coerced to NaN during the sequence validity check (`np.isfinite`).
- Out-of-range AQI rows (flagged by `aqi_training_eligible = False` or `aqi_long_gap_flag = True`) were excluded from training sequences.

---

## 3. Exploratory Data Analysis

### AQI trends

Per-city AQI time-series plots are in `data/eda/{city}_aqi_trend.png`. Key observations:

- Delhi and Kolkata show pronounced high-AQI periods (200–300+), consistent with seasonal pollution events.
- Visakhapatnam, Hyderabad and Chennai show moderate baseline AQI (60–130) with less extreme spikes.
- Mumbai and Bengaluru show comparatively stable, lower AQI readings.

### Feature correlations with AQI

Pearson correlations are recorded in `data/eda/{city}_correlations.csv` and `data/evaluation/day1_correlations.csv`. Heatmaps are in `data/eda/{city}_correlation.png`.

Key patterns across cities:
- PM2.5 and PM10 have the strongest positive correlations with AQI (r = 0.59–0.79 across cities), consistent with Indian AQI calculation methodology.
- NO2 is strongly correlated with AQI in Chennai (r = 0.85) and Hyderabad (r = 0.74) but weakly elsewhere.
- Humidity shows a consistent negative correlation with AQI (r = −0.05 to −0.57), likely reflecting the dilution or wet deposition of particulates.
- Temperature, wind speed and pressure show weak to moderate correlations, varying by city.
- Traffic speed metrics were included in the initial feature exploration (`select_features.py`) but are not in the final model feature set, since their availability in the processed dataset was insufficient.

Summary graphs (average AQI by city, historical trends, feature-level correlations) are in `data/graphs/`.

---

## 4. Preprocessing Pipeline

### Script: `prepare_training_sequences.py`

**Input:** `data/processed/{city}_model_dataset.csv` for all 7 cities

**Steps:**

1. Parse timestamps as UTC, sort chronologically, resample to strict 1-hour frequency (`asfreq("1h")`).
2. For each city, build sliding-window sequences:
   - Input window: 24 consecutive hourly rows (lookback)
   - Target: AQI at +1h, +3h, +6h, +24h relative to window end
   - A sequence is accepted only if all 24 input rows and all 4 target rows are finite (no NaN, no Inf)
   - Rows with `aqi_training_eligible = False` or `aqi_long_gap_flag = True` cause the containing sequence(s) to be dropped
3. Assign sequences to train/validation/test splits using a strict chronological 70/15/15 cut on the city's hour index. A guard gap equal to `lookback + max(horizon)` = 48 hours is left between splits to prevent leakage.
4. Concatenate sequences from all 7 cities.
5. Fit z-score normalization parameters (mean and std per feature) on the training set only. Apply to all splits.
6. Save `X_train/val/test.npy`, `y_train/val/test.npy`, and `feature_scaler.npz`.

**Feature set (6 features, in model input order):**

| Index | Feature | Rationale |
|---|---|---|
| 0 | aqi_extended_estimate | Direct prediction target; most informative lag feature |
| 1 | temperature_c | Weather driver; affects atmospheric dispersion |
| 2 | humidity_percent | Negatively correlated with AQI; affects particulate behaviour |
| 3 | pressure_hpa | Influences inversion layers and pollutant trapping |
| 4 | wind_speed_kmh | Dilution and transport of pollutants |
| 5 | precipitation_mm | Wet deposition; strong AQI reduction during rain events |

Pollutant columns (PM2.5, PM10, NO2, O3, CO) were considered but excluded from the final model features due to their sparse coverage across cities and hours. Including them would have dropped the number of valid training sequences significantly.

**Dataset split sizes:**

| Split | Sequences | Shape |
|---|---|---|
| Training | 916 | (916, 24, 6) |
| Validation | 67 | (67, 24, 6) |
| Test | 71 | (71, 24, 6) |

**Normalization parameters (training set, per feature):**

| Feature | Mean | Std |
|---|---|---|
| aqi_extended_estimate | 112.49 | 92.77 |
| temperature_c | 26.70 | 3.54 |
| humidity_percent | 70.95 | 16.70 |
| pressure_hpa | 985.00 | 37.42 |
| wind_speed_kmh | 7.60 | 3.39 |
| precipitation_mm | 0.079 | 0.342 |

AQI targets (`y`) are kept on their original scale. The scaler is saved to `data/ml_ready/feature_scaler.npz` and loaded at inference time.

---

## 5. Prediction Requirements

| Horizon | Description |
|---|---|
| +1 hour | Near-term forecast; most useful for immediate decisions |
| +3 hours | Short-term outlook |
| +6 hours | Half-day planning |
| +24 hours | Day-ahead advisory |

Both models output all four horizons simultaneously from a single forward pass.

---

## 6. Model Architectures

Both models share the same input/output specification.

- **Input shape:** `(batch, 24, 6)` — 24-hour lookback, 6 features
- **Output shape:** `(batch, 4)` — predicted AQI at +1h, +3h, +6h, +24h

### LSTM (`ml/lstm_model.py`)

```
Input(shape=(24, 6))
LSTM(64, return_sequences=True)
Dropout(0.2)
LSTM(32)
Dropout(0.2)
Dense(32, activation='relu')
Dense(4)
```

### GRU (`ml/gru_model.py`)

```
Input(shape=(24, 6))
GRU(64, return_sequences=True)
Dropout(0.2)
GRU(32)
Dropout(0.2)
Dense(32, activation='relu')
Dense(4)
```

**Training configuration (`ml/training_config.py`):**

| Parameter | Value |
|---|---|
| Loss | MSE |
| Optimizer | Adam (lr=0.001) |
| Batch size | 16 |
| Max epochs | 50 |
| Early stopping | patience=7, monitor=val_loss, restore_best_weights=True |
| Shuffle | False (preserves time order within each epoch) |
| Random seed | 42 |

---

## 7. Training Results

Learning curves (loss and MAE per epoch) are saved in:
- `data/evaluation/plots/training_curves_lstm.png`
- `data/evaluation/plots/training_curves_gru.png`
- `data/evaluation/plots/training_curves_comparison.png`

### LSTM

- Epochs trained: 35 (early stopping triggered)
- Best epoch: 28
- Best validation MSE: 14,469
- Best validation MAE: 72.64

The LSTM validation loss plateaued early around epoch 13 and showed no meaningful improvement through epoch 35. Training loss continued decreasing, indicating a degree of overfitting. The model's output converged to a near-constant value close to the training mean, which explains the high test MAE.

### GRU

- Epochs trained: 50 (ran to max epochs)
- Best epoch: 46
- Best validation MSE: 264.87
- Best validation MAE: 11.34

The GRU showed much more consistent learning. Validation loss fell steadily from epoch 13 onward and converged well, with training and validation loss tracking together in later epochs. This suggests the GRU generalised significantly better than the LSTM on this dataset size.

---

## 8. Test Set Evaluation

### Overall results (`data/evaluation/model_metrics.csv`)

| Model | 1h MAE | 3h MAE | 6h MAE | 24h MAE |
|---|---|---|---|---|
| Persistence | **1.88** | **4.55** | **8.57** | 34.01 |
| GRU | 18.03 | 17.74 | 17.99 | 38.18 |
| LSTM | 45.52 | 44.20 | 41.57 | **35.22** |

| Model | 1h RMSE | 3h RMSE | 6h RMSE | 24h RMSE |
|---|---|---|---|---|
| Persistence | **3.42** | **6.96** | **12.95** | 53.05 |
| GRU | 35.74 | 37.97 | 41.43 | 61.33 |
| LSTM | 55.60 | 54.58 | 51.51 | 44.71 |

**Key finding:** Persistence (last observed AQI propagated forward) outperforms both neural networks at 1h, 3h and 6h horizons by a large margin. This indicates the AQI time series is highly autocorrelated at short horizons. At 24h, LSTM becomes competitive with persistence while GRU diverges.

Actual vs predicted values for all test sequences are in `data/evaluation/actual_vs_predicted.csv`. Prediction comparison plots (actual, LSTM, GRU, persistence) for each horizon are in `data/evaluation/plots/prediction_{1,3,6,24}h.png`.

### City-level breakdown (`data/evaluation/city_model_metrics.csv`)

GRU performs well for Visakhapatnam (1h MAE 11.7), Mumbai (1h MAE 5.7), Bengaluru (1h MAE 8.8) and Kolkata (1h MAE 4.8). It struggles significantly for Delhi (1h MAE 60.0), which has high AQI variance and limited training sequences in the test period. LSTM performs poorly across all cities at short horizons.

---

## 9. Model Comparison and Selection

| Criterion | LSTM | GRU | Persistence |
|---|---|---|---|
| Short-term accuracy (1–6h) | Poor | Moderate | Best |
| Long-term accuracy (24h) | Moderate | Poor | Moderate |
| Training convergence | Poor (plateau) | Good | N/A |
| Generalisation | Weak | Moderate | N/A |
| Inference speed | Fast | Fast | Trivial |

**Recommendation:** GRU is the better-performing neural network model on this dataset. However, the persistence baseline outperforms both at short horizons. The deployed forecast endpoint serves LSTM, GRU and persistence side-by-side, enabling comparison. Neither neural network is recommended for health-critical decisions in the current form; they require more training data, particularly for high-variance cities like Delhi and Kolkata.

---

## 10. Saved Artifacts

| File | Description |
|---|---|
| `models/lstm_model.keras` | Trained LSTM model (best weights from early stopping) |
| `models/gru_model.keras` | Trained GRU model (best weights at epoch 50) |
| `models/lstm_history.json` | Per-epoch loss and MAE for LSTM |
| `models/gru_history.json` | Per-epoch loss and MAE for GRU |
| `data/ml_ready/feature_scaler.npz` | Z-score parameters, feature names, horizons |
| `data/ml_ready/X_train/val/test.npy` | Normalised input sequences |
| `data/ml_ready/y_train/val/test.npy` | AQI targets (original scale) |
| `data/evaluation/model_metrics.csv` | MAE + RMSE across horizons and models |
| `data/evaluation/city_model_metrics.csv` | Per-city MAE + RMSE breakdown |
| `data/evaluation/actual_vs_predicted.csv` | Full test set predictions |
| `data/evaluation/plots/prediction_{1,3,6,24}h.png` | Actual vs predicted plots |
| `data/evaluation/plots/training_curves_{lstm,gru}.png` | Individual learning curves |
| `data/evaluation/plots/training_curves_comparison.png` | Side-by-side val loss comparison |
| `data/eda/{city}_statistics.csv` | Per-city descriptive statistics |
| `data/eda/{city}_correlations.csv` | Per-city feature-AQI correlations |
| `data/eda/{city}_aqi_trend.png` | Per-city AQI time-series plot |
| `data/eda/{city}_correlation.png` | Per-city correlation heatmap |
| `data/evaluation/day1_correlations.csv` | Consolidated cross-city correlation table |
| `data/graphs/average_aqi_by_city.png` | Bar chart: average AQI by city |
| `data/graphs/aqi_trends.png` | Multi-city AQI trend overlay |
| `data/graphs/aqi_correlations.png` | Feature-level AQI correlation bar chart |

# AirSense Day 3 — Spatial Interpolation and Localized AQI Estimation

## Overview

Day 3 adds the ability to estimate AQI at any geographic location, including places with no direct monitoring station, by interpolating from nearby station readings. Two algorithms are implemented: **Inverse Distance Weighting (IDW)** and **Ordinary Kriging**. Both are exposed through a live API and visualised on the dashboard map.

---

## 1. Station Data Sources

Station readings come from two providers already integrated in Milestone 1:

- **WAQI** — provides one live AQI reading for the nearest station to any coordinate
- **OpenAQ** — provides per-pollutant concentration readings (PM2.5, PM10, NO2, O3, CO) from up to 3 nearby stations within 25 km

Each station carries: `id`, `name`, `latitude`, `longitude`, `distance_km`, and `measurements`. The `get_current_air_quality()` service is reused directly — the interpolation layer reads from whatever stations it returns.

Geographical areas without direct coverage are identified by the `is_covered` flag: a point is considered covered when at least **2 stations** lie within **50 km**.

---

## 2. Inverse Distance Weighting (IDW)

**Algorithm:**

```
estimate = Σ(wᵢ · vᵢ) / Σ(wᵢ)   where wᵢ = 1 / dᵢ²
```

Each station's AQI value `vᵢ` is weighted by the inverse square of its distance `dᵢ` from the query point. Nearby stations dominate; distant ones contribute little.

**Special cases:**
- If a station is within **0.05 km** of the query point it is treated as an exact observation and its value is returned directly.
- Stations beyond **100 km** are excluded.

**Strengths:** Simple, fast, no distributional assumptions, always produces a result if at least one station is available.

**Limitations:** Smooth gradients even where pollution changes sharply; influenced heavily by outlier stations.

---

## 3. Ordinary Kriging

**Algorithm:**

Kriging fits a **variogram** (a model of how spatial correlation decays with distance) to the available station readings, then uses it to find optimal interpolation weights. The result includes both an estimate and a **variance** (σ²) that quantifies interpolation uncertainty.

AirSense uses PyKrige with an **exponential variogram model**:

```
γ(h) = c₀ + c₁ · (1 - exp(-h / a))
```

where `h` is the separation distance, `c₀` is the nugget, `c₁` is the sill, and `a` is the range.

**Minimum stations required:** 3 non-collinear points. With fewer, the system falls back to IDW automatically.

**Strengths:** Statistically optimal under its assumptions; provides uncertainty estimates; handles uneven station distributions better than IDW.

**Limitations:** Assumes stationarity (pollution correlation is the same everywhere — not always true); requires at least 3 stations; slower than IDW.

---

## 4. Comparison and Evaluation

The `/api/air-quality/compare-methods` endpoint runs both algorithms at the same query point. If a `reference_aqi` is supplied (a known ground-truth value from a station at that exact point), absolute errors are computed:

```
idw_error     = |IDW estimate − reference|
kriging_error = |Kriging estimate − reference|
```

The `better_method` field identifies which performed better, or `"tie"` if errors are equal.

**Observed behaviour on live data (7 Indian cities):**

- With 1–3 stations (typical for most city queries), Kriging falls back to IDW since the variogram cannot be reliably fitted.
- With 4+ stations, Kriging generally produces smoother estimates and non-zero variance values.
- Both methods converge at short distances to actual station readings.
- IDW is preferred for real-time use; Kriging adds value where many stations are available.

---

## 5. Coverage Handling

A query is flagged as `is_covered: false` when fewer than 2 stations are within 50 km. In this case:
- Both algorithms still attempt an estimate (returning a result is more useful than nothing)
- A warning message is included in the response
- The heatmap grid uses reduced opacity (12% vs 35%) for uncovered cells
- The frontend displays "⚠️ Limited coverage" in the stats

---

## 6. Heatmap Grid

The `/api/air-quality/heatmap/{city}` endpoint builds a **10×10 interpolated grid** over the city's bounding box. IDW or Kriging is applied independently at each of the 100 grid points. The result is returned as a list of `{lat, lon, aqi, is_covered}` values.

The frontend renders this as semi-transparent coloured rectangles on the Leaflet map, giving a spatial pollution overview for the whole city.

---

## 7. New API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/air-quality/interpolated?lat=&lon=&method=` | Estimate AQI at a point using IDW or Kriging |
| GET | `/api/air-quality/compare-methods?lat=&lon=&reference_aqi=` | Run both methods and compare |
| GET | `/api/air-quality/heatmap/{city}?method=` | Build an interpolated grid over a city |

All endpoints reuse the existing WAQI + OpenAQ station fetch with the 10-minute cache.

---

## 8. Frontend Changes

- **`PollutionMap.tsx`** — enhanced with:
  - AQI-coloured station markers (green → amber → orange → red → purple → dark red)
  - Interpolated estimate marker (colour matches AQI category)
  - Semi-transparent heatmap grid rectangles using `Rectangle` from `react-leaflet`
  - AQI category legend below the map

- **`InterpolationPanel.tsx`** — new component with:
  - Method selector (IDW / Kriging)
  - Stat cards for estimated AQI, method, nearest station distance, Kriging variance
  - The enhanced map with heatmap overlay
  - IDW vs Kriging comparison table

- **`Dashboard.tsx`** — new "Localized AQI Estimation" section between Your Location and Forecasts

- **`api.ts`** — added types and functions: `getInterpolatedAQI`, `compareInterpolationMethods`, `getCityHeatmap`

---

## 9. Files Created / Modified

| File | Change |
|---|---|
| `backend/services/interpolation.py` | IDW, Kriging, comparison, heatmap grid engine |
| `backend/api/interpolation.py` | 3 FastAPI endpoints |
| `backend/schemas/interpolation.py` | Pydantic response models |
| `backend/main.py` | Registered interpolation router |
| `backend/tests/test_interpolation.py` | 24 unit tests (all passing) |
| `frontend/src/components/PollutionMap.tsx` | AQI colours, heatmap layer, interpolated marker |
| `frontend/src/components/InterpolationPanel.tsx` | New full interpolation UI panel |
| `frontend/src/pages/Dashboard.tsx` | Added InterpolationPanel section |
| `frontend/src/services/api.ts` | Added interpolation types and API calls |
| `docs/day3_spatial_interpolation.md` | This document |

---

## 10. Test Results

```
67 passed in 10.91s
```

24 new tests cover: station reading extraction, IDW weighting correctness, exact-match handling, coverage flag logic, Kriging fallback, compare_methods error calculation, and heatmap grid dimensions.

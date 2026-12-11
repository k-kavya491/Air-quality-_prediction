# Milestone 3 — Completion Report

## Overview

Milestone 3 delivers a smart, personalised air quality service integrating all
Milestone 2 prediction capabilities with real-time alerts, user health preferences,
and an interactive dashboard.

**Technologies used:** React, Leaflet.js, Recharts, FastAPI, Firebase Cloud Messaging (ready)

---

## Task 1 — Smart Route Recommendation ✅

**Location:** Alerts & Forecast → Route Planner tab

### What was built
- Route pollution estimator using predicted/estimated AQI per segment (IDW interpolation)
- Up to 3 alternative routes compared by pollution score, distance, and duration
- Routes ranked: 🟢 Best (green) · 🟡 2nd (yellow) · 🔴 Worst (red)
- Place-name input — no coordinates needed (Nominatim geocoding)
- Interactive Leaflet map showing route lines and AQI-coloured segment dots

### API
```
POST /api/route/pollution-estimate
GET  /api/route/geocode?place=...
```

---

## Task 2 — Real-Time AQI Alerts ✅

**Location:** Alerts & Forecast → Live Alerts tab

### What was built
- Alert check against user's personal threshold (auto-adjusted for sensitive groups)
- Short health advice: "Wear a mask outdoors. Limit time outside."
- Alert levels: none / warning / danger
- Auto-refresh every 10 minutes
- Firebase Cloud Messaging service worker ready (`public/firebase-messaging-sw.js`)
- Push notifications activate once Firebase credentials are added to `.env`

### API
```
POST /api/alerts/check         → { aqi, category, alert_triggered, short_advice, ... }
POST /api/alerts/fcm-token     → store FCM token
GET  /api/alerts/fcm-token/{id}
```

---

## Task 3 — AQI Overview with Visualisation ✅

**Location:** Dashboard + Alerts & Forecast → AQI Overview tab

### What was built
| Feature | Location | Technology |
|---|---|---|
| Current AQI stat card | Dashboard top row | React + FastAPI |
| AQI by station bar chart | Dashboard | React custom BarChart |
| AQI category breakdown | Dashboard | React |
| Weather + Traffic + Pollutants | Dashboard | React + OpenWeatherMap/TomTom |
| Air Quality Map (heatmap) | Alerts & Forecast → AQI Overview | Leaflet.js + IDW |
| AQI Trend chart | Alerts & Forecast → AQI Overview | Recharts LineChart |
| 1–24h Forecast | Alerts & Forecast → Forecast tab | LSTM/GRU + React |

### Trend chart
- 24h → 24 data points
- 7 Days → 168 data points
- 30 Days → 336 data points (full historical dataset)
- Source: InfluxDB live when sufficient data, historical CSV fallback

### API
```
GET /api/trends/history?city=visakhapatnam&hours=24
GET /api/forecast/{city}
GET /api/air-quality/interpolated?lat=...&lon=...
GET /api/air-quality/heatmap/{city}
```

---

## Task 4 — User Preferences & Personalised Advisories ✅

**Location:** Alerts & Forecast → Live Alerts tab (top section)

### What was built
- Health profile: Asthma / Elderly / Child checkboxes
- Personalised AQI alert threshold (sensitive groups: 100, general: 150)
- Inline profile editor — edit directly on the page, saves to database
- Personalised travel recommendation (can travel? best time? route tip?)
- Personalised activity advice (unrestricted / light only / indoors)
- Protective measures list (mask, purifier, seal windows, etc.)

### Advisory logic examples
| AQI | Profile | Travel | Activity |
|---|---|---|---|
| 45 | Any | ✅ All routes fine | 🏃 All activities |
| 120 | Healthy | ✅ Short trips OK | 🚶 Light only |
| 120 | Asthma | 🚫 Avoid travel | 🏠 Indoors |
| 175 | Any | 🚫 Avoid travel | 🏠 Indoors |
| 250 | Any | 🚫 Emergency only | 🏠 N95 required |

### API
```
POST /api/advisory/personalised  → travel, activity, measures, sensitive_advice
GET  /api/advisory/profile-summary/{user_id}
```

---

## Task 5 — Integration & Testing ✅

### Integration test results

**Total: 277 tests passed, 0 failed**

| Test file | Tests | Coverage |
|---|---|---|
| test_integration_m3.py | 42 | Full pipeline across 7 cities + 5 locations |
| test_milestone3.py | 12 | Alert API, FCM tokens, Trends API |
| test_end_to_end.py | 21 | All 4 pipelines end-to-end |
| test_geocoding.py | 17 | Place-name geocoding |
| test_route_pollution.py | 17 | Route segmentation + exposure |
| test_route_pollution_scenarios.py | 31 | 11 city-pair scenarios |
| test_forecast_api.py | 7 | Forecast for all 7 cities |
| test_forecast_service.py | 15 | Live window retrieval |
| test_health_advice.py | 19 | EPA AQI classifications |
| test_prediction_uncertainty.py | 13 | 90% prediction intervals |
| test_interpolation.py | 15 | IDW + Kriging |
| test_model_registry.py | 17 | Version management |
| test_users.py | 14 | Auth + profiles |
| Others | 22 | Environment, cleaner, failures |

### Integration test scenarios (test_integration_m3.py)

**Forecast integration** — all 7 cities verified:
- visakhapatnam, hyderabad, delhi, mumbai, chennai, bengaluru, kolkata

**Spatial interpolation** — 5 real city locations:
- Visakhapatnam city centre, Delhi CP, Mumbai Bandra, Hyderabad Hitech City, Chennai Central

**Route estimator** — 5 city pairs:
- Vizag: RK Beach → Airport
- Delhi: Connaught Place → Noida Sector 18
- Mumbai: Bandra West → Vashi
- Bengaluru: MG Road → Electronic City
- Hyderabad: Hitech City → Secunderabad

**Advisory** — across AQI spectrum:
- AQI 30 (Good) through AQI 350 (Hazardous)
- Healthy, asthma, elderly profiles

**Pipeline chains tested:**
1. Forecast → Advisory (use predicted AQI for travel advice)
2. Interpolation → Alert (estimate AQI, then check threshold)
3. Route → Advisory (use route AQI for activity advice)

---

## All API Endpoints (31 total)

| Category | Endpoint | Method |
|---|---|---|
| Health | `/api/health` | GET |
| Health | `/api/health/db` | GET |
| Users | `/api/users/register` | POST |
| Users | `/api/users/login` | POST |
| Users | `/api/users/{id}` | GET/PUT |
| Users | `/api/users/{id}/profile` | GET/PUT |
| Users | `/api/users/{id}/password` | PUT |
| Location | `/api/location` | POST |
| Location | `/api/location/{id}/latest` | GET |
| Air Quality | `/api/air-quality/current` | GET |
| Air Quality | `/api/air-quality/interpolated` | GET |
| Air Quality | `/api/air-quality/compare-methods` | GET |
| Air Quality | `/api/air-quality/heatmap/{city}` | GET |
| Environmental | `/api/environmental/current` | GET |
| Dashboard | `/api/dashboard/cities` | GET |
| Dashboard | `/api/dashboard/overview` | GET |
| **Forecast** | `/api/forecast/{city}` | GET |
| **Trends** | `/api/trends/history` | GET |
| **Alerts** | `/api/alerts/check` | POST |
| **Alerts** | `/api/alerts/fcm-token` | POST |
| **Alerts** | `/api/alerts/fcm-token/{id}` | GET |
| **Advisory** | `/api/advisory/personalised` | POST |
| **Advisory** | `/api/advisory/profile-summary/{id}` | GET |
| **Route** | `/api/route/geocode` | GET |
| **Route** | `/api/route/pollution-estimate` | POST |
| Admin | `/api/admin/registry` | GET |
| Admin | `/api/admin/registry/current` | GET |
| Admin | `/api/admin/registry/{v}/evaluate` | GET |
| Admin | `/api/admin/promote/{v}` | POST |
| Admin | `/api/admin/retrain` | POST |

---

## Known Limitations

| Limitation | Detail |
|---|---|
| Firebase push | Requires Firebase project credentials in `.env` to activate |
| Route response time | ~5–15s depending on API availability |
| Advisory uses city average AQI | Not hyper-local — reflects monitoring station average |
| 30-day trend uses CSV | Falls back to historical CSV; InfluxDB collects data over time |

---

## Running the Application

```powershell
# 1. Databases
cd c:\projects\airsense
docker compose up -d

# 2. Backend (wait 40-60s for TF models)
cd backend
.\venv\Scripts\activate
python -m uvicorn main:app --port 8000

# 3. Frontend
cd ..\frontend
npm run dev
```

Open: **http://localhost:5173**

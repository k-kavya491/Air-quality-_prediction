# AirSense — Deployment Status

**Last updated:** 26 November 2026  
**Status:** ✅ Fully operational

---

## Running Services

| Service | URL | Status |
|---|---|---|
| Frontend (React + Vite dev) | http://localhost:5173 | ✅ Running |
| Backend (FastAPI + uvicorn) | http://127.0.0.1:8000 | ✅ Running |
| Swagger API docs | http://127.0.0.1:8000/docs | ✅ Available |
| PostgreSQL | localhost:5432 | ✅ Running (Docker) |
| InfluxDB | localhost:8086 | ✅ Running (Docker) |

---

## Start Commands

```powershell
# 1. Databases
cd c:\projects\airsense
docker compose up -d

# 2. Backend
cd backend
.\venv\Scripts\activate
uvicorn main:app --reload

# 3. Frontend (new terminal)
cd frontend
npm run dev
```

---

## Test Results

```
132 passed, 1 warning
```

| Suite | Tests | What it covers |
|---|---|---|
| test_users | 14 | Registration, login, profile, password |
| test_interpolation | 15 | IDW, Kriging, heatmap, coverage |
| test_forecast_service | 15 | LSTM/GRU/Persistence forecast logic |
| test_forecast_api | 5 | Forecast API endpoint |
| test_environment_failures | 11 | Environmental API error handling |
| test_environmental_cleaner | 7 | Data cleaning pipeline |
| test_route_pollution | 17 | Segmentation, AQI, exposure, comparison |
| test_route_pollution_scenarios | 31 | 11 city-pair scenarios (Vizag, Delhi, Mumbai…) |
| test_geocoding | 17 | Nominatim geocoding + place-name routes |
| **Total** | **132** | |

---

## All 22 API Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Service status |
| GET | `/api/health/db` | PostgreSQL + InfluxDB check |
| POST | `/api/users/register` | Register new user |
| POST | `/api/users/login` | Login |
| GET | `/api/users/{id}` | Get user |
| PUT | `/api/users/{id}` | Update name |
| PUT | `/api/users/{id}/password` | Change password |
| GET | `/api/users/{id}/profile` | Get health profile |
| PUT | `/api/users/{id}/profile` | Update health profile |
| POST | `/api/location` | Submit geolocation |
| GET | `/api/location/{id}/latest` | Latest saved location |
| GET | `/api/air-quality/current` | Live AQI + pollutants |
| GET | `/api/air-quality/interpolated` | IDW/Kriging AQI estimate |
| GET | `/api/air-quality/compare-methods` | IDW vs Kriging |
| GET | `/api/air-quality/heatmap/{city}` | City AQI grid |
| GET | `/api/environmental/current` | AQI + weather + traffic |
| GET | `/api/dashboard/cities` | City list |
| GET | `/api/dashboard/overview` | City AQI overview |
| GET | `/api/forecast/{city}` | 1–24h AQI forecasts |
| GET | `/api/route/geocode` | Place name → coordinates |
| POST | `/api/route/pollution-estimate` | Route pollution comparison |
| GET | `/` | Root health check |

---

## Features Completed

### Day 1 — Data Integration
- ✅ WAQI live AQI
- ✅ OpenAQ pollutant measurements
- ✅ OpenWeatherMap weather
- ✅ TomTom traffic
- ✅ InfluxDB time-series storage
- ✅ PostgreSQL user database
- ✅ User registration, login, health profiles, alerts

### Day 2 — ML Forecasting
- ✅ LSTM model (1–24 h horizons)
- ✅ GRU model
- ✅ Persistence baseline
- ✅ Quality-filtered training (71 sequences × 32 h)
- ✅ Live vs historical dataset handling
- ✅ `/api/forecast/{city}` for all 7 cities

### Day 3 — Spatial Interpolation
- ✅ IDW (Inverse Distance Weighting)
- ✅ Ordinary Kriging (PyKrige)
- ✅ City heatmap grid (10×10)
- ✅ Interactive Leaflet map with station markers
- ✅ Coverage flag (≥2 stations within 50 km)

### Day 4 — Route Pollution Estimator
- ✅ TomTom routing — up to 3 alternative routes
- ✅ Arc-length segment sampling (10 points/route)
- ✅ Concurrent AQI fetch (ThreadPoolExecutor) — ~4s response
- ✅ IDW interpolation per segment
- ✅ Exposure formula: Σ(AQI × time_hours)
- ✅ Multi-route ranking by total exposure
- ✅ **Place-name input** — type "Visakhapatnam Airport", no coordinates
- ✅ Nominatim geocoding (free, no API key)
- ✅ Autocomplete dropdown (55 locations across 7 cities)
- ✅ Quick-fill buttons for 5 common routes
- ✅ Interactive route map with coloured AQI dots
- ✅ Fallback AQI + coverage warnings
- ✅ 65 tests (17 unit + 31 scenario + 17 geocoding)
- ✅ Full documentation in `docs/day4_route_pollution_estimator.md`

---

## Route Planner Usage

**In the browser at http://localhost:5173:**

1. Log in → scroll to 🛣️ Route Pollution Planner
2. Type origin, e.g. `RK Beach` → select from dropdown
3. Type destination, e.g. `Airport` → select from dropdown
4. Click **🛣️ Estimate Route Pollution**
5. Results appear in ~4 seconds

**Or via API:**
```bash
curl -X POST http://127.0.0.1:8000/api/route/pollution-estimate \
  -H "Content-Type: application/json" \
  -d '{"from_place":"RK Beach, Visakhapatnam","to_place":"Visakhapatnam Airport"}'
```

**Visakhapatnam example pairs:**

| From | To |
|---|---|
| RK Beach, Visakhapatnam | Visakhapatnam Airport |
| Visakhapatnam Railway Station | Rushikonda Beach, Visakhapatnam |
| Gajuwaka, Visakhapatnam | MVP Colony, Visakhapatnam |
| Steel Plant, Visakhapatnam | Dwaraka Nagar, Visakhapatnam |

---

## Known Limitations

| Area | Limitation |
|---|---|
| Route response time | ~4s normally; up to 30s on slow API connections |
| Exposure unit | AQI·hours — relative comparison only, not absolute health metric |
| Traffic-aware AQI | Not modelled — uses current readings, not time-of-day predictions |
| ML forecasting | Persistence baseline outperforms LSTM/GRU on short-term test MAE |
| Kriging | Requires ≥3 non-collinear stations; falls back to IDW otherwise |

---

## Environment Variables (`backend/.env`)

```env
WAQI_TOKEN=<waqi_token>
OWM_KEY=<openweathermap_key>
OPENAQ_KEY=<openaq_key>
TOMTOM_API_KEY=<tomtom_key>
GOOGLE_MAPS_KEY=<google_key>   # optional — Nominatim used by default

INFLUX_URL=http://localhost:8086
INFLUX_TOKEN=my-super-token
INFLUX_ORG=airsense
INFLUX_BUCKET=aqi_readings
POSTGRES_URL=postgresql://postgres:password@localhost:5432/airsense
FRONTEND_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

# AirSense: AI-Powered Air Quality Prediction and Smart Mobility

A full-stack application for monitoring localized Air Quality Index (AQI), weather and traffic conditions. AirSense combines environmental data with location information to support future pollution-aware travel recommendations and health advisories.

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| HTTP Client | Axios |
| Backend | Python, FastAPI |
| Time-series Database | InfluxDB 2.7 |
| User Database | PostgreSQL 16 |
| Air Quality Data | WAQI, OpenAQ |
| Weather Data | OpenWeatherMap |
| Traffic Data | TomTom |
| Containerization | Docker, Docker Compose |
| Version Control | Git, GitHub |
| API Testing | Postman |

## Project Structure

```text
airsense/
├── backend/
│   ├── api/
│   ├── core/
│   ├── db/
│   ├── ingestion/
│   ├── schemas/
│   ├── services/
│   ├── tests/
│   ├── main.py
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── components/
│       ├── hooks/
│       ├── pages/
│       ├── services/
│       └── utils/
├── .postman/
├── docs/
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

## Prerequisites

- Git
- Python 3.10 or newer
- Node.js (LTS) and npm
- Docker Desktop
- VS Code (recommended)

## Setup and Startup

### 1. Start Docker databases

From the project root:

```powershell
docker compose up -d
```

The root `.env` file must contain the Docker Compose configuration variables:

```dotenv
INFLUXDB_INIT_USERNAME=your_username
INFLUXDB_INIT_PASSWORD=your_password
INFLUXDB_INIT_ORG=airsense
INFLUXDB_INIT_BUCKET=aqi_readings
INFLUXDB_INIT_ADMIN_TOKEN=your_admin_token

POSTGRES_USER=your_username
POSTGRES_PASSWORD=your_password
POSTGRES_DB=airsense_db
```

These are example variable names. Use the credentials configured for your own database containers.

Check the containers:

```powershell
docker compose ps
```

Services:
- InfluxDB: http://localhost:8086
- PostgreSQL: localhost:5432

### 2. Configure backend environment variables

Create `backend/.env` with your own API keys and database connection settings:

```dotenv
WAQI_TOKEN=your_waqi_token
OWM_KEY=your_openweathermap_key
OPENAQ_KEY=your_openaq_key
TOMTOM_API_KEY=your_tomtom_api_key

INFLUX_URL=http://localhost:8086
INFLUX_TOKEN=your_influx_token
INFLUX_ORG=airsense
INFLUX_BUCKET=aqi_readings

POSTGRES_URL=your_postgresql_connection_url

FRONTEND_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Use credentials matching your local database configuration. Do not share or commit environment files.

### 3. Configure frontend environment variables

Create `frontend/.env` if needed:

```dotenv
VITE_API_URL=http://localhost:8000/api
```

### 4. Run the backend

Open a terminal:

```powershell
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Backend:
- API: http://localhost:8000
- Interactive API documentation: http://localhost:8000/docs

### 5. Run the frontend

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Frontend: http://localhost:5173

## API Health Check

The backend health endpoint is:

```http
GET /api/health
```

Test it using:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
```

## Environmental Data Integration

The backend integrates the following data sources:

- **WAQI:** Air Quality Index information.
- **OpenAQ:** Pollutant measurements such as PM2.5, PM10, NO2, O3 and CO, where available.
- **OpenWeatherMap:** Temperature, humidity, pressure, wind and weather conditions.
- **TomTom:** Traffic speed and travel-time information.

The combined environmental endpoint is:

```http
GET /api/environmental/current?lat=17.6868&lon=83.2183
```

It retrieves environmental information for the requested coordinates, processes the available data, and attempts to store historical readings in InfluxDB.

## Data Storage

- InfluxDB stores historical environmental readings.
- PostgreSQL is configured for relational application data.
- Docker Compose manages both database services.

InfluxDB Data Explorer: http://localhost:8086

## Development Notes

- Python files and folders use `snake_case`.
- React components use `PascalCase`.
- Frontend source files currently use TypeScript (`.ts` and `.tsx`).
- Keep API keys and credentials in environment files.
- Do not commit `.env` files.
- Use the API documentation at `/docs` to inspect and test backend endpoints.

## API Endpoints

The AirSense backend provides the following FastAPI endpoints.

| Category | Endpoint | Purpose |
|---|---|---|
| Health | `GET /api/health` | Backend health check |
| Health | `GET /api/health/db` | Database connectivity (PostgreSQL + InfluxDB) |
| Users | `POST /api/users/register` | User registration |
| Users | `POST /api/users/login` | User login |
| Users | `GET/PUT /api/users/{user_id}` | User details and name update |
| Users | `GET/PUT /api/users/{user_id}/profile` | Health sensitivity and alert preferences |
| Users | `PUT /api/users/{user_id}/password` | Password change |
| Location | `POST /api/location` | Submit geolocation |
| Location | `GET /api/location/{user_id}/latest` | Latest saved location |
| Air Quality | `GET /api/air-quality/current` | Current AQI and pollutant measurements |
| Air Quality | `GET /api/air-quality/interpolated` | IDW or Kriging AQI estimate at any point |
| Air Quality | `GET /api/air-quality/compare-methods` | IDW vs Kriging comparison |
| Air Quality | `GET /api/air-quality/heatmap/{city}` | City-wide interpolated AQI grid |
| Environmental | `GET /api/environmental/current` | Combined AQI + weather + traffic |
| Dashboard | `GET /api/dashboard/cities` | Supported cities list |
| Dashboard | `GET /api/dashboard/overview` | City AQI overview |
| Forecast | `GET /api/forecast/{city}` | LSTM/GRU/Persistence AQI forecasts (1–24 h) |
| Route | `GET /api/route/geocode` | Convert place name to coordinates (Nominatim) |
| Route | `POST /api/route/pollution-estimate` | Multi-route pollution exposure comparison |

Interactive API documentation: `http://localhost:8000/docs`

## Testing and Verification

### Backend Testing

```powershell
cd backend
python -m pytest tests -v
```

**Latest verified result: 132 passed, 1 warning**

| Test file | Tests | Coverage |
|---|---|---|
| `test_users.py` | 14 | User registration, login, profile, password |
| `test_interpolation.py` | 15 | IDW, Kriging, heatmap grid, coverage |
| `test_forecast_service.py` | 15 | LSTM/GRU/Persistence forecast service |
| `test_forecast_api.py` | 5 | Forecast API endpoint |
| `test_environment_failures.py` | 11 | Environmental API error handling |
| `test_environmental_cleaner.py` | 7 | Data cleaning pipeline |
| `test_route_pollution.py` | 17 | Route segmentation, AQI, exposure, comparison |
| `test_route_pollution_scenarios.py` | 31 | 11 real-world city-pair scenarios |
| `test_geocoding.py` | 17 | Nominatim geocoding + route-with-place-names |

### Manual Route Pollution Test

With backend running, test with place names (no coordinates needed):

```powershell
curl.exe -X POST "http://127.0.0.1:8000/api/route/pollution-estimate" `
  -H "Content-Type: application/json" `
  -d "{\"from_place\":\"RK Beach, Visakhapatnam\",\"to_place\":\"Visakhapatnam Airport\"}"
```

Expected: JSON with `routes` (up to 3), `comparison` ranked by exposure, `recommended_label`.

### Frontend Build

```powershell
cd frontend
npm run build
```

Build succeeds in ~1 second, output to `dist/`.

### Integration Verified

- User registration, login, profile management, password change
- City AQI dashboard with bar chart and category breakdown
- Weather, traffic, and pollutant measurements
- Browser geolocation with interactive map
- Spatial interpolation (IDW + Kriging) with heatmap overlay
- AQI forecasts (LSTM, GRU, Persistence — 1 to 24 hours)
- Route Pollution Planner — type any place name, get ranked routes in ~4 seconds
- Route pollution estimation with multi-route comparison (Visakhapatnam, Delhi, Mumbai, Hyderabad, Bengaluru scenarios)
- AQI fallback and coverage warnings on routes with limited monitoring data

## Development Status

### Day 1 — Project Setup

- [x] Development environment configured
- [x] Git repository initialized
- [x] React frontend and FastAPI backend initialized
- [x] Frontend/backend communication established
- [x] Initial project documentation created

### Day 2 — Database and User Management

- [x] PostgreSQL and InfluxDB configured
- [x] Database connection settings configured
- [x] User registration and login implemented
- [x] User profile management implemented
- [x] Health sensitivity settings implemented
- [x] Initial dashboard developed

### Day 3 — Location and Air Quality Integration

- [x] Browser geolocation integration
- [x] Location permission and error handling
- [x] Location API integration
- [x] WAQI and OpenAQ integration
- [x] Pollutant data processing
- [x] Current air quality API
- [x] Frontend AQI and pollutant display

### Day 4 — Environmental Data Integration

- [x] OpenWeatherMap weather integration
- [x] TomTom traffic integration
- [x] Environmental data cleaning and aggregation
- [x] Combined environmental API
- [x] Historical environmental data storage
- [x] Automated backend tests
- [x] Integration testing for available environmental sources

### Day 5 — Dashboard and Integration

- [x] Environmental dashboard
- [x] AQI and pollutant display
- [x] Interactive pollution map
- [x] Frontend/backend API integration
- [x] Application error handling implemented
- [x] Database records verified
- [x] Dashboard end-to-end testing passed
- [x] API endpoints verified
- [x] Technical documentation updated

Milestone demonstration and final submission remain pending.

## Known Limitations

- The machine-learning AQI forecasting model has not yet been implemented.
- The dashboard displays a forecasting-pending message instead of unverified predictions.
- Pollution-aware route recommendations are planned for future development.
- Health advisories and automated notifications require further development or verification.
- External APIs may experience rate limits, network failures, or unavailable measurements.
- Additional provider failure scenarios and automatic collection scheduling require verification.
- Environmental data availability varies by location and provider.

## Milestone 1 Summary

AirSense is a full-stack environmental monitoring application developed using React, TypeScript, FastAPI, PostgreSQL, and InfluxDB.

The application integrates air quality, weather, traffic, and location information into an environmental dashboard. It supports user management, pollutant visualization, historical environmental data storage, and an interactive pollution map.

The core Day 1–5 implementation and integration tests have been completed. Final demonstration and submission remain.
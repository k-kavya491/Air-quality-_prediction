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

## Development Status

### Completed and verified

- [x] Development environment and Git repository
- [x] React frontend and FastAPI backend setup
- [x] Frontend-to-backend health check
- [x] InfluxDB and PostgreSQL Docker configuration
- [x] WAQI and OpenAQ integration
- [x] OpenWeatherMap integration
- [x] TomTom traffic integration
- [x] Browser geolocation integration and permission/error handling
- [x] Current air quality API
- [x] Environmental data cleaning and aggregation
- [x] Combined environmental API
- [x] Historical environmental storage in InfluxDB

### Pending or requiring further verification

- [ ] User registration and authentication
- [ ] User profile and health sensitivity settings
- [ ] Database and user API testing
- [ ] Additional external API failure and edge-case tests
- [ ] Scheduler verification for automatic data collection
- [ ] Frontend weather and traffic display
- [ ] Machine-learning AQI prediction model
- [ ] Pollution-aware route recommendations
- [ ] Health advisories and notifications

## Known Limitations

- The prediction model and route recommendation features are not yet implemented.
- The dashboard prediction section currently uses sample data.
- External APIs may have rate limits or availability restrictions.
- API credentials and database passwords must be kept private and configured securely.
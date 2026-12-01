"""
End-to-end integration tests  (Task 14)

Tests the complete prediction pipeline:
  1. Forecast API → model inference → health advice → uncertainty intervals
  2. Spatial interpolation API → IDW estimate
  3. Route pollution API → geocode → route → segment AQI → exposure
  4. Environmental API → combined AQI + weather + traffic
  5. Dashboard API → city overview
  6. Health advice enrichment on forecast output
  7. Prediction interval enrichment on forecast output
  8. Admin registry API — readable without errors

All external calls (InfluxDB, TomTom, WAQI, OpenAQ, Nominatim) are mocked.
"""

import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

# ── Stub tensorflow before any import ─────────────────────────────────────
_tf_stub = ModuleType("tensorflow")
_tf_stub.keras = MagicMock()
_tf_stub.errors = MagicMock()
_tf_stub.errors.OpError = Exception
sys.modules.setdefault("tensorflow", _tf_stub)
for _sub in ("tensorflow.keras", "tensorflow.keras.models",
             "tensorflow.keras.layers", "tensorflow.keras.optimizers"):
    sys.modules.setdefault(_sub, MagicMock())
# ──────────────────────────────────────────────────────────────────────────

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

FEATURES = [
    "aqi_extended_estimate", "temperature_c", "humidity_percent",
    "pressure_hpa", "wind_speed_kmh", "precipitation_mm",
]
HORIZONS = [1, 3, 6, 24]


def _mock_scaler():
    return {
        "features": np.array(FEATURES),
        "horizons": np.array(HORIZONS),
        "mean": np.zeros(len(FEATURES), dtype=np.float32),
        "std": np.ones(len(FEATURES), dtype=np.float32),
    }


def _mock_live_window():
    base = datetime(2026, 11, 1, 0, 0, 0, tzinfo=timezone.utc)
    rows = [{"hour": base + timedelta(hours=i), **{f: 85.0 for f in FEATURES}}
            for i in range(24)]
    return {"window": pd.DataFrame(rows),
            "last_observation": base + timedelta(hours=23)}


def _mock_model():
    m = MagicMock()
    m.predict.return_value = np.array([[50.0, 55.0, 60.0, 80.0]], dtype=np.float32)
    return m


# ── 1. Forecast pipeline ──────────────────────────────────────────────────

class TestForecastPipeline:

    @patch("api.forecast.np.load")
    @patch("api.forecast.get_live_forecast_window")
    @patch("api.forecast._load_model")
    def test_forecast_includes_health_advice(self, mock_model, mock_live, mock_load):
        mock_load.return_value = _mock_scaler()
        mock_live.return_value = _mock_live_window()
        mock_model.return_value = _mock_model()

        r = client.get("/api/forecast/visakhapatnam")
        assert r.status_code == 200
        forecasts = r.json()["forecasts"]
        assert len(forecasts) == 4
        for f in forecasts:
            assert "health_advice" in f, f"Missing health_advice in {f}"
            assert "category" in f["health_advice"]
            assert "outdoor_activity" in f["health_advice"]

    @patch("api.forecast.np.load")
    @patch("api.forecast.get_live_forecast_window")
    @patch("api.forecast._load_model")
    def test_forecast_includes_prediction_interval(self, mock_model, mock_live, mock_load):
        mock_load.return_value = _mock_scaler()
        mock_live.return_value = _mock_live_window()
        mock_model.return_value = _mock_model()

        r = client.get("/api/forecast/visakhapatnam")
        assert r.status_code == 200
        forecasts = r.json()["forecasts"]
        for f in forecasts:
            assert "prediction_interval" in f
            pi = f["prediction_interval"]
            assert "lower_90" in pi
            assert "upper_90" in pi
            assert pi["lower_90"] <= pi["upper_90"]
            assert pi["lower_90"] >= 0

    @patch("api.forecast.np.load")
    @patch("api.forecast.get_live_forecast_window")
    @patch("api.forecast._load_model")
    def test_forecast_response_structure_complete(self, mock_model, mock_live, mock_load):
        mock_load.return_value = _mock_scaler()
        mock_live.return_value = _mock_live_window()
        mock_model.return_value = _mock_model()

        r = client.get("/api/forecast/delhi")
        assert r.status_code == 200
        body = r.json()
        required = {"city", "status", "data_source", "last_observation",
                    "latest_estimated_aqi", "forecasts", "warning"}
        assert required <= set(body.keys())
        assert body["city"] == "delhi"

    def test_unsupported_city_returns_404(self):
        r = client.get("/api/forecast/atlantis")
        assert r.status_code == 404

    @pytest.mark.parametrize("city", [
        "visakhapatnam", "hyderabad", "delhi", "mumbai",
        "chennai", "bengaluru", "kolkata"
    ])
    @patch("api.forecast.np.load")
    @patch("api.forecast.get_live_forecast_window")
    @patch("api.forecast._load_model")
    def test_all_seven_cities_return_200(self, mock_model, mock_live, mock_load, city):
        mock_load.return_value = _mock_scaler()
        mock_live.return_value = _mock_live_window()
        mock_model.return_value = _mock_model()
        r = client.get(f"/api/forecast/{city}")
        assert r.status_code == 200


# ── 2. Spatial interpolation pipeline ────────────────────────────────────

class TestInterpolationPipeline:

    def _mock_aq(self, *args, **kwargs):
        return {
            "aqi": {"value": 85, "category": "Moderate", "source": "waqi"},
            "stations": [
                {
                    "id": "s1", "name": "Vizag Station 1",
                    "latitude": 17.69, "longitude": 83.22,
                    "distance_km": 1.5, "source": "waqi",
                    "aqi_value": 85,
                    "measurements": [],
                }
            ],
            "pollutants": [], "warnings": [],
            "retrieved_at": datetime.now(timezone.utc),
        }

    @patch("services.air_quality.get_current_air_quality")
    def test_idw_interpolation_returns_estimate(self, mock_aq):
        mock_aq.side_effect = self._mock_aq
        r = client.get("/api/air-quality/interpolated?lat=17.6868&lon=83.2185&method=idw")
        assert r.status_code == 200
        body = r.json()
        assert "estimated_aqi" in body
        assert body["method"] == "idw"

    @patch("services.air_quality.get_current_air_quality")
    def test_compare_methods_returns_both(self, mock_aq):
        mock_aq.side_effect = self._mock_aq
        r = client.get("/api/air-quality/compare-methods?lat=17.6868&lon=83.2185")
        assert r.status_code == 200
        body = r.json()
        assert "idw" in body
        assert "kriging" in body


# ── 3. Route pollution pipeline ───────────────────────────────────────────

class TestRoutePipeline:

    def _mock_geocode(self, place):
        coords = {
            "RK Beach, Visakhapatnam": {"lat": 17.7141, "lon": 83.3012,
                                         "formatted_address": "RK Beach, Visakhapatnam"},
            "Visakhapatnam Airport":   {"lat": 17.7214, "lon": 83.2245,
                                         "formatted_address": "Visakhapatnam Airport"},
        }
        from ingestion.errors import ExternalAPIError
        if place not in coords:
            raise ExternalAPIError(f"Not found: {place}")
        return coords[place]

    def _mock_routes(self, *a, **kw):
        return [{
            "label": "Route 1", "distance_m": 15000, "duration_s": 1500,
            "waypoints": [{"lat": 17.71 + i * 0.001, "lon": 83.30} for i in range(10)],
        }]

    def _mock_aqi(self, lat, lon):
        return 85.0, True, "idw"

    @patch("ingestion.geocoding_client.geocode")
    @patch("ingestion.routing_client.fetch_routes")
    @patch("services.route_pollution._aqi_at_point")
    def test_route_with_place_names_returns_200(self, mock_aqi, mock_routes, mock_geo):
        mock_geo.side_effect = self._mock_geocode
        mock_routes.side_effect = self._mock_routes
        mock_aqi.side_effect = self._mock_aqi

        r = client.post("/api/route/pollution-estimate", json={
            "from_place": "RK Beach, Visakhapatnam",
            "to_place": "Visakhapatnam Airport",
        })
        assert r.status_code == 200

    @patch("ingestion.geocoding_client.geocode")
    @patch("ingestion.routing_client.fetch_routes")
    @patch("services.route_pollution._aqi_at_point")
    def test_route_response_has_comparison_and_recommendation(
            self, mock_aqi, mock_routes, mock_geo):
        mock_geo.side_effect = self._mock_geocode
        mock_routes.side_effect = self._mock_routes
        mock_aqi.side_effect = self._mock_aqi

        r = client.post("/api/route/pollution-estimate", json={
            "from_place": "RK Beach, Visakhapatnam",
            "to_place": "Visakhapatnam Airport",
        })
        body = r.json()
        assert "comparison" in body
        assert "recommended_label" in body
        assert len(body["comparison"]) >= 1

    @patch("ingestion.geocoding_client.geocode")
    @patch("ingestion.routing_client.fetch_routes")
    @patch("services.route_pollution._aqi_at_point")
    def test_route_segments_have_aqi_and_exposure(
            self, mock_aqi, mock_routes, mock_geo):
        mock_geo.side_effect = self._mock_geocode
        mock_routes.side_effect = self._mock_routes
        mock_aqi.side_effect = self._mock_aqi

        r = client.post("/api/route/pollution-estimate", json={
            "from_place": "RK Beach, Visakhapatnam",
            "to_place": "Visakhapatnam Airport",
        })
        route = r.json()["routes"][0]
        for seg in route["segments"]:
            assert seg["estimated_aqi"] > 0
            assert seg["exposure_aqi_hours"] > 0
            assert "is_covered" in seg


# ── 4. Environmental data pipeline ───────────────────────────────────────

class TestEnvironmentalPipeline:

    @patch("services.air_quality.get_current_air_quality")
    @patch("ingestion.weather_client.fetch_weather")
    @patch("ingestion.traffic_client.fetch_traffic")
    def test_environmental_returns_combined_data(
            self, mock_traffic, mock_weather, mock_aq):
        mock_aq.return_value = {
            "aqi": {"value": 90, "category": "Moderate", "source": "waqi"},
            "stations": [], "pollutants": [], "warnings": [],
            "retrieved_at": datetime.now(timezone.utc),
        }
        mock_weather.return_value = {
            "temperature_c": 28.0, "humidity_percent": 65.0,
            "pressure_hpa": 1010.0, "wind_speed_mps": 3.5,
            "condition": "Clear", "source": "openweathermap",
        }
        mock_traffic.return_value = {
            "current_speed_kmh": 45.0, "free_flow_speed_kmh": 60.0,
            "road_closed": False, "source": "tomtom",
        }
        r = client.get("/api/environmental/current?lat=17.6868&lon=83.2185")
        assert r.status_code == 200
        body = r.json()
        assert "weather" in body or "sources_available" in body


# ── 5. Dashboard pipeline ─────────────────────────────────────────────────

class TestDashboardPipeline:

    def test_cities_endpoint_returns_all_seven(self):
        r = client.get("/api/dashboard/cities")
        assert r.status_code == 200
        cities = r.json()
        assert len(cities) == 7
        keys = [c["key"] for c in cities]
        assert "visakhapatnam" in keys
        assert "delhi" in keys

    def test_health_check_returns_ok(self):
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"


# ── 6. Admin registry pipeline ───────────────────────────────────────────

class TestAdminPipeline:

    def test_registry_endpoint_returns_200(self):
        r = client.get("/api/admin/registry")
        assert r.status_code == 200
        body = r.json()
        assert "versions" in body

    def test_current_production_endpoint_returns_200(self):
        r = client.get("/api/admin/registry/current")
        assert r.status_code == 200
        body = r.json()
        assert "current_production" in body
        assert "has_production_model" in body

    def test_evaluate_nonexistent_version_returns_not_eligible(self):
        r = client.get("/api/admin/registry/nonexistent_v999/evaluate")
        assert r.status_code in (200, 404)

    def test_retrain_unsupported_city_returns_404(self):
        r = client.post("/api/admin/retrain", json={"city": "atlantis"})
        assert r.status_code == 404

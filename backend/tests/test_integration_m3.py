"""
Milestone 3 — Integration Tests (Task 2)

Tests the full pipeline integration across:
  - Forecast prediction (Milestone 2 LSTM/GRU)
  - Spatial interpolation / IDW estimation
  - Route pollution estimator
  - Personalised advisory
  - Alert check with user profiles

Covers multiple cities and locations to ensure the system works
across different geographies with varied pollution levels.
"""

import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

# ── Stub tensorflow ────────────────────────────────────────────────────────
_tf_stub = ModuleType("tensorflow")
_tf_stub.keras = MagicMock()
_tf_stub.errors = MagicMock()
_tf_stub.errors.OpError = Exception
sys.modules.setdefault("tensorflow", _tf_stub)
for _sub in ("tensorflow.keras","tensorflow.keras.models",
             "tensorflow.keras.layers","tensorflow.keras.optimizers"):
    sys.modules.setdefault(_sub, MagicMock())
# ──────────────────────────────────────────────────────────────────────────

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

FEATURES = ["aqi_extended_estimate","temperature_c","humidity_percent",
            "pressure_hpa","wind_speed_kmh","precipitation_mm"]
HORIZONS = [1, 3, 6, 24]

CITIES = ["visakhapatnam", "delhi", "mumbai", "hyderabad", "chennai", "bengaluru", "kolkata"]

LOCATIONS = [
    ("Visakhapatnam city",   17.6868, 83.2185),
    ("Delhi Connaught Place", 28.6315, 77.2167),
    ("Mumbai Bandra",         19.0596, 72.8295),
    ("Hyderabad Hitech City", 17.4435, 78.3772),
    ("Chennai Central",       13.0827, 80.2707),
]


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
    return {"window": pd.DataFrame(rows), "last_observation": base + timedelta(hours=23)}

def _mock_model():
    m = MagicMock()
    m.predict.return_value = np.array([[120.0, 125.0, 130.0, 145.0]], dtype=np.float32)
    return m

def _mock_aq_moderate(lat, lon):
    return {
        "aqi": {"value": 85, "category": "Moderate", "source": "waqi"},
        "stations": [{"id":"s1","name":"Station","latitude":lat+0.01,"longitude":lon+0.01,
                      "distance_km":1.5,"source":"waqi","aqi_value":85,"measurements":[]}],
        "pollutants":[],"warnings":[],"retrieved_at":datetime.now(timezone.utc),
    }

def _mock_aq_unhealthy(lat, lon):
    return {
        "aqi": {"value": 175, "category": "Unhealthy", "source": "waqi"},
        "stations": [{"id":"s1","name":"Station","latitude":lat+0.01,"longitude":lon+0.01,
                      "distance_km":2.0,"source":"waqi","aqi_value":175,"measurements":[]}],
        "pollutants":[],"warnings":[],"retrieved_at":datetime.now(timezone.utc),
    }


# ══════════════════════════════════════════════════════════════════════
# 1. FORECAST INTEGRATION — all 7 cities
# ══════════════════════════════════════════════════════════════════════

class TestForecastIntegration:

    @pytest.mark.parametrize("city", CITIES)
    @patch("api.forecast.np.load")
    @patch("api.forecast.get_live_forecast_window")
    @patch("api.forecast._load_model")
    def test_forecast_works_for_all_cities(self, mock_model, mock_live, mock_load, city):
        mock_load.return_value = _mock_scaler()
        mock_live.return_value = _mock_live_window()
        mock_model.return_value = _mock_model()

        r = client.get(f"/api/forecast/{city}")
        assert r.status_code == 200, f"{city}: {r.text}"
        body = r.json()
        assert body["city"] == city
        assert len(body["forecasts"]) == 4

    @patch("api.forecast.np.load")
    @patch("api.forecast.get_live_forecast_window")
    @patch("api.forecast._load_model")
    def test_forecast_includes_health_advice_and_intervals(self, mock_model, mock_live, mock_load):
        mock_load.return_value = _mock_scaler()
        mock_live.return_value = _mock_live_window()
        mock_model.return_value = _mock_model()

        r = client.get("/api/forecast/visakhapatnam")
        assert r.status_code == 200
        for f in r.json()["forecasts"]:
            assert "health_advice" in f
            assert "prediction_interval" in f
            assert f["prediction_interval"]["lower_90"] <= f["prediction_interval"]["upper_90"]

    @patch("api.forecast.np.load")
    @patch("api.forecast.get_live_forecast_window")
    @patch("api.forecast._load_model")
    def test_forecast_values_in_valid_aqi_range(self, mock_model, mock_live, mock_load):
        mock_load.return_value = _mock_scaler()
        mock_live.return_value = _mock_live_window()
        mock_model.return_value = _mock_model()

        r = client.get("/api/forecast/delhi")
        assert r.status_code == 200
        for f in r.json()["forecasts"]:
            assert 0 <= f["gru"] <= 500


# ══════════════════════════════════════════════════════════════════════
# 2. SPATIAL INTERPOLATION — multiple locations
# ══════════════════════════════════════════════════════════════════════

class TestSpatialIntegration:

    @pytest.mark.parametrize("name,lat,lon", LOCATIONS)
    @patch("services.air_quality.get_current_air_quality")
    def test_idw_interpolation_at_multiple_locations(self, mock_aq, name, lat, lon):
        mock_aq.side_effect = _mock_aq_moderate
        r = client.get(f"/api/air-quality/interpolated?lat={lat}&lon={lon}&method=idw")
        assert r.status_code == 200, f"{name}: {r.text}"
        body = r.json()
        assert "estimated_aqi" in body
        assert body["method"] == "idw"

    @pytest.mark.parametrize("name,lat,lon", LOCATIONS)
    @patch("services.air_quality.get_current_air_quality")
    def test_compare_methods_at_multiple_locations(self, mock_aq, name, lat, lon):
        mock_aq.side_effect = _mock_aq_moderate
        r = client.get(f"/api/air-quality/compare-methods?lat={lat}&lon={lon}")
        assert r.status_code == 200, f"{name}: {r.text}"
        body = r.json()
        assert "idw" in body
        assert "kriging" in body

    @pytest.mark.parametrize("city", ["visakhapatnam", "delhi", "mumbai"])
    @patch("services.air_quality.get_current_air_quality")
    def test_heatmap_for_multiple_cities(self, mock_aq, city):
        mock_aq.side_effect = _mock_aq_moderate
        r = client.get(f"/api/air-quality/heatmap/{city}")
        assert r.status_code == 200, f"{city}: {r.text}"
        body = r.json()
        assert len(body["grid"]) > 0


# ══════════════════════════════════════════════════════════════════════
# 3. ROUTE ESTIMATOR — multiple origin/destination pairs
# ══════════════════════════════════════════════════════════════════════

ROUTE_PAIRS = [
    ("Vizag city to airport",        "RK Beach, Visakhapatnam",         "Visakhapatnam Airport"),
    ("Delhi CP to Noida",            "Connaught Place, New Delhi",       "Sector 18, Noida"),
    ("Mumbai Bandra to Navi Mumbai", "Bandra West, Mumbai",              "Vashi, Navi Mumbai"),
    ("Bengaluru MG Rd to Elec City", "MG Road, Bengaluru",              "Electronic City, Bengaluru"),
    ("Hyderabad Hitech to Secundbad","Hitech City, Hyderabad",           "Secunderabad Railway Station"),
]

GEOCODE_MAP = {
    "RK Beach, Visakhapatnam":        {"lat": 17.7141, "lon": 83.3012, "formatted_address": "RK Beach"},
    "Visakhapatnam Airport":          {"lat": 17.7214, "lon": 83.2245, "formatted_address": "Vizag Airport"},
    "Connaught Place, New Delhi":     {"lat": 28.6315, "lon": 77.2167, "formatted_address": "CP Delhi"},
    "Sector 18, Noida":               {"lat": 28.5706, "lon": 77.3220, "formatted_address": "Noida Sec 18"},
    "Bandra West, Mumbai":            {"lat": 19.0596, "lon": 72.8295, "formatted_address": "Bandra"},
    "Vashi, Navi Mumbai":             {"lat": 19.0771, "lon": 73.0075, "formatted_address": "Vashi"},
    "MG Road, Bengaluru":             {"lat": 12.9716, "lon": 77.6099, "formatted_address": "MG Road Blr"},
    "Electronic City, Bengaluru":     {"lat": 12.8406, "lon": 77.6761, "formatted_address": "Elec City"},
    "Hitech City, Hyderabad":         {"lat": 17.4435, "lon": 78.3772, "formatted_address": "Hitech City"},
    "Secunderabad Railway Station":   {"lat": 17.4399, "lon": 78.4983, "formatted_address": "Secunderabad"},
}

def _geocode_mock(place):
    from ingestion.errors import ExternalAPIError
    if place in GEOCODE_MAP:
        return GEOCODE_MAP[place]
    raise ExternalAPIError(f"Not found: {place}")

def _make_route(from_lat, from_lon, to_lat, to_lon, *args, **kwargs):
    return [{
        "label": "Route 1", "distance_m": 15000, "duration_s": 1800,
        "waypoints": [
            {"lat": from_lat + (to_lat-from_lat)*i/9, "lon": from_lon + (to_lon-from_lon)*i/9}
            for i in range(10)
        ],
    }]

def _aqi_mock(lat, lon):
    return 90.0, True, "idw"


class TestRouteIntegration:

    @pytest.mark.parametrize("name,from_place,to_place", ROUTE_PAIRS)
    @patch("ingestion.geocoding_client.geocode")
    @patch("ingestion.routing_client.fetch_routes")
    @patch("services.route_pollution._aqi_at_point")
    def test_route_estimation_for_multiple_city_pairs(
            self, mock_aqi, mock_routes, mock_geo, name, from_place, to_place):
        mock_geo.side_effect = _geocode_mock
        mock_routes.side_effect = _make_route
        mock_aqi.side_effect = _aqi_mock

        r = client.post("/api/route/pollution-estimate", json={
            "from_place": from_place, "to_place": to_place
        })
        assert r.status_code == 200, f"{name}: {r.text}"
        body = r.json()
        assert "recommended_label" in body
        assert len(body["comparison"]) >= 1
        assert body["comparison"][0]["total_exposure"] > 0

    @patch("ingestion.geocoding_client.geocode")
    @patch("ingestion.routing_client.fetch_routes")
    @patch("services.route_pollution._aqi_at_point")
    def test_route_ranks_by_pollution_exposure(self, mock_aqi, mock_routes, mock_geo):
        """Verify comparison is sorted by total_exposure ascending."""
        mock_geo.side_effect = _geocode_mock

        def _two_routes(from_lat, from_lon, to_lat, to_lon, *a, **kw):
            return [
                {"label":"Route 1","distance_m":15000,"duration_s":3600,
                 "waypoints":[{"lat":from_lat,"lon":from_lon},{"lat":to_lat,"lon":to_lon}]},
                {"label":"Route 2","distance_m":12000,"duration_s":1800,
                 "waypoints":[{"lat":from_lat+0.01,"lon":from_lon},{"lat":to_lat,"lon":to_lon}]},
            ]
        mock_routes.side_effect = _two_routes
        mock_aqi.side_effect = _aqi_mock

        r = client.post("/api/route/pollution-estimate", json={
            "from_place": "RK Beach, Visakhapatnam",
            "to_place": "Visakhapatnam Airport",
        })
        assert r.status_code == 200
        comparison = r.json()["comparison"]
        exposures = [c["total_exposure"] for c in comparison]
        assert exposures == sorted(exposures), "Routes must be sorted by exposure"


# ══════════════════════════════════════════════════════════════════════
# 4. PERSONALISED ADVISORY — user health profiles
# ══════════════════════════════════════════════════════════════════════

class TestAdvisoryIntegration:

    @pytest.mark.parametrize("aqi,expected_travel", [
        (30,  True),   # Good — travel OK
        (90,  True),   # Moderate — travel OK
        (130, True),   # Sensitive — healthy person can travel
        (175, False),  # Unhealthy — no travel
        (250, False),  # Very Unhealthy — no travel
    ])
    def test_travel_advice_by_aqi(self, aqi, expected_travel):
        r = client.post("/api/advisory/personalised", json={"aqi": aqi})
        assert r.status_code == 200
        assert r.json()["travel"]["can_travel"] == expected_travel

    @pytest.mark.parametrize("aqi,profile,expect_stricter", [
        (120, {"has_asthma": True,  "is_elderly": False, "is_child": False}, True),
        (120, {"has_asthma": False, "is_elderly": True,  "is_child": False}, True),
        (120, {"has_asthma": False, "is_elderly": False, "is_child": False}, False),
    ])
    def test_sensitive_groups_get_stricter_advice(self, aqi, profile, expect_stricter):
        r = client.post("/api/advisory/personalised", json={"aqi": aqi, **profile})
        assert r.status_code == 200
        body = r.json()
        if expect_stricter:
            # Sensitive groups at AQI 120 should NOT be allowed to travel
            assert body["travel"]["can_travel"] is False
            assert body["sensitive_advice"] is not None
        else:
            # Healthy person at AQI 120 can still do light travel
            assert body["travel"]["can_travel"] is True

    def test_protective_measures_increase_with_aqi(self):
        low  = client.post("/api/advisory/personalised", json={"aqi": 30}).json()
        high = client.post("/api/advisory/personalised", json={"aqi": 250}).json()
        assert len(high["protective_measures"]) > len(low["protective_measures"])

    def test_advisory_response_has_all_fields(self):
        r = client.post("/api/advisory/personalised", json={"aqi": 100})
        assert r.status_code == 200
        body = r.json()
        required = {"aqi","category","color","user_threshold","alert_triggered",
                    "general_advice","travel","activity","protective_measures","is_personalised"}
        assert required <= set(body.keys())


# ══════════════════════════════════════════════════════════════════════
# 5. END-TO-END PIPELINE — forecast → advisory → alert
# ══════════════════════════════════════════════════════════════════════

class TestFullPipeline:

    @patch("api.forecast.np.load")
    @patch("api.forecast.get_live_forecast_window")
    @patch("api.forecast._load_model")
    def test_forecast_then_advisory_pipeline(self, mock_model, mock_live, mock_load):
        """Get forecast, use +1h prediction to get advisory."""
        mock_load.return_value = _mock_scaler()
        mock_live.return_value = _mock_live_window()
        mock_model.return_value = _mock_model()

        # Step 1: get forecast
        r1 = client.get("/api/forecast/visakhapatnam")
        assert r1.status_code == 200
        forecast_aqi = r1.json()["forecasts"][0]["gru"]

        # Step 2: get advisory for that forecasted AQI
        r2 = client.post("/api/advisory/personalised", json={"aqi": forecast_aqi})
        assert r2.status_code == 200
        advisory = r2.json()
        assert advisory["aqi"] == round(forecast_aqi, 1)
        assert "travel" in advisory
        assert "activity" in advisory

    @patch("services.air_quality.get_current_air_quality")
    def test_interpolation_then_alert_pipeline(self, mock_aq):
        """Get IDW AQI estimate, then check alert for that location."""
        mock_aq.side_effect = _mock_aq_unhealthy

        # Step 1: interpolate AQI
        r1 = client.get("/api/air-quality/interpolated?lat=17.6868&lon=83.2185")
        assert r1.status_code == 200
        estimated_aqi = r1.json()["estimated_aqi"]

        # Step 2: check alert for same location
        r2 = client.post("/api/alerts/check", json={"lat": 17.6868, "lon": 83.2185})
        assert r2.status_code == 200
        assert r2.json()["aqi"] > 0

    @patch("ingestion.geocoding_client.geocode")
    @patch("ingestion.routing_client.fetch_routes")
    @patch("services.route_pollution._aqi_at_point")
    def test_route_then_advisory_pipeline(self, mock_aqi, mock_routes, mock_geo):
        """Get route pollution, then get advisory for the worst AQI."""
        mock_geo.side_effect = _geocode_mock
        mock_routes.side_effect = _make_route
        mock_aqi.side_effect = _aqi_mock

        # Step 1: get route pollution
        r1 = client.post("/api/route/pollution-estimate", json={
            "from_place": "RK Beach, Visakhapatnam",
            "to_place": "Visakhapatnam Airport",
        })
        assert r1.status_code == 200
        route_aqi = r1.json()["routes"][0]["avg_aqi"] or 90.0

        # Step 2: get advisory for that AQI level
        r2 = client.post("/api/advisory/personalised", json={"aqi": route_aqi})
        assert r2.status_code == 200
        assert r2.json()["category"] is not None

    def test_trends_api_for_multiple_cities(self):
        """Trend API returns data for all 7 cities."""
        for city in CITIES:
            r = client.get(f"/api/trends/history?city={city}&hours=24")
            assert r.status_code == 200, f"{city} trend failed"
            assert "data" in r.json()

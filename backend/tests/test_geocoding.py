"""
Tests for ingestion/geocoding_client.py and GET /api/route/geocode

Covers:
- Nominatim success path: returns lat, lon, formatted_address
- Nominatim empty results: falls through to error
- API endpoint: 200 on valid place, 503 on unresolvable place
- Coordinate values are in plausible range for Indian cities
"""

from unittest.mock import patch, MagicMock
import pytest
from fastapi.testclient import TestClient

from ingestion.geocoding_client import geocode
from ingestion.errors import ExternalAPIError
from main import app

client = TestClient(app)


# ── Unit tests for geocode() ───────────────────────────────────────────────

class TestGeocodeFunction:

    def _nominatim_hit(self, lat="17.7214", lon="83.2245", name="Visakhapatnam Airport"):
        return [{"lat": lat, "lon": lon, "display_name": name}]

    def test_returns_lat_lon_on_success(self):
        with patch("ingestion.geocoding_client.get_json", return_value=self._nominatim_hit()):
            result = geocode("Visakhapatnam Airport")
        assert result["lat"] == pytest.approx(17.7214, abs=0.001)
        assert result["lon"] == pytest.approx(83.2245, abs=0.001)

    def test_returns_formatted_address(self):
        with patch("ingestion.geocoding_client.get_json",
                   return_value=self._nominatim_hit(name="Vizag Airport, Andhra Pradesh")):
            result = geocode("Visakhapatnam Airport")
        assert "Vizag Airport" in result["formatted_address"]

    def test_empty_results_raises_error(self):
        with patch("ingestion.geocoding_client.get_json", return_value=[]):
            with pytest.raises(ExternalAPIError):
                geocode("xyzzy_nonexistent_place_123")

    def test_nominatim_failure_then_no_google_key_raises(self):
        with patch("ingestion.geocoding_client.get_json",
                   side_effect=ExternalAPIError("Nominatim timed out")):
            with patch("ingestion.geocoding_client.settings") as mock_settings:
                mock_settings.GOOGLE_MAPS_KEY = None
                with pytest.raises(ExternalAPIError, match="Could not find location"):
                    geocode("some place")

    def test_empty_string_raises_error(self):
        with pytest.raises(ExternalAPIError, match="empty"):
            geocode("   ")

    def test_lat_lon_are_floats(self):
        with patch("ingestion.geocoding_client.get_json",
                   return_value=self._nominatim_hit(lat="28.6139", lon="77.2090")):
            result = geocode("Delhi")
        assert isinstance(result["lat"], float)
        assert isinstance(result["lon"], float)

    def test_indian_cities_in_plausible_range(self):
        cities = [
            ("17.6868", "83.2185"),   # Visakhapatnam
            ("28.6139", "77.2090"),   # Delhi
            ("19.0760", "72.8777"),   # Mumbai
            ("12.9716", "77.5946"),   # Bengaluru
        ]
        for lat_s, lon_s in cities:
            with patch("ingestion.geocoding_client.get_json",
                       return_value=self._nominatim_hit(lat=lat_s, lon=lon_s)):
                result = geocode("test city")
            lat, lon = result["lat"], result["lon"]
            assert 6.0 <= lat <= 37.0, f"Lat {lat} out of India range"
            assert 68.0 <= lon <= 97.0, f"Lon {lon} out of India range"


# ── API endpoint tests ─────────────────────────────────────────────────────

class TestGeocodeEndpoint:

    def test_geocode_endpoint_returns_200_on_valid_place(self):
        mock_result = [{"lat": "17.7214", "lon": "83.2245",
                        "display_name": "Visakhapatnam Airport"}]
        with patch("ingestion.geocoding_client.get_json", return_value=mock_result):
            r = client.get("/api/route/geocode?place=Visakhapatnam+Airport")
        assert r.status_code == 200
        body = r.json()
        assert "lat" in body
        assert "lon" in body
        assert "formatted_address" in body

    def test_geocode_endpoint_lat_lon_values(self):
        mock_result = [{"lat": "17.7214", "lon": "83.2245",
                        "display_name": "Visakhapatnam Airport, Andhra Pradesh"}]
        with patch("ingestion.geocoding_client.get_json", return_value=mock_result):
            r = client.get("/api/route/geocode?place=Visakhapatnam+Airport")
        body = r.json()
        assert body["lat"] == pytest.approx(17.7214, abs=0.001)
        assert body["lon"] == pytest.approx(83.2245, abs=0.001)

    def test_geocode_endpoint_503_on_not_found(self):
        with patch("ingestion.geocoding_client.get_json", return_value=[]):
            with patch("ingestion.geocoding_client.settings") as mock_settings:
                mock_settings.GOOGLE_MAPS_KEY = None
                r = client.get("/api/route/geocode?place=xyzzy_no_such_place")
        assert r.status_code == 503

    def test_geocode_endpoint_missing_place_param(self):
        r = client.get("/api/route/geocode")
        assert r.status_code == 422

    def test_geocode_endpoint_empty_place_param(self):
        # FastAPI Query(min_length=1) rejects empty string
        r = client.get("/api/route/geocode?place=")
        assert r.status_code == 422


# ── Route endpoint with place names ───────────────────────────────────────

class TestRoutePollutionWithPlaceNames:

    def _mock_geocode(self, place: str) -> dict:
        coords = {
            "RK Beach, Visakhapatnam": (17.7141, 83.3012, "RK Beach, Visakhapatnam"),
            "Visakhapatnam Airport":   (17.7214, 83.2245, "Visakhapatnam Airport"),
        }
        lat, lon, addr = coords.get(place, (17.6868, 83.2185, place))
        return {"lat": lat, "lon": lon, "formatted_address": addr}

    def _mock_routes(self, *args, **kwargs):
        return [{
            "label": "Route 1",
            "distance_m": 15000,
            "duration_s": 1500,
            "waypoints": [
                {"lat": 17.7141 + i * 0.001, "lon": 83.3012}
                for i in range(10)
            ],
        }]

    def _mock_aqi(self, lat, lon):
        return 85.0, True, "idw"

    def test_route_with_place_names_returns_200(self):
        with patch("ingestion.geocoding_client.geocode", side_effect=self._mock_geocode), \
             patch("ingestion.routing_client.fetch_routes", side_effect=self._mock_routes), \
             patch("services.route_pollution._aqi_at_point", side_effect=self._mock_aqi):
            r = client.post("/api/route/pollution-estimate", json={
                "from_place": "RK Beach, Visakhapatnam",
                "to_place": "Visakhapatnam Airport",
            })
        assert r.status_code == 200

    def test_route_response_includes_resolved_labels(self):
        with patch("ingestion.geocoding_client.geocode", side_effect=self._mock_geocode), \
             patch("ingestion.routing_client.fetch_routes", side_effect=self._mock_routes), \
             patch("services.route_pollution._aqi_at_point", side_effect=self._mock_aqi):
            r = client.post("/api/route/pollution-estimate", json={
                "from_place": "RK Beach, Visakhapatnam",
                "to_place": "Visakhapatnam Airport",
            })
        body = r.json()
        assert body["from_label"] == "RK Beach, Visakhapatnam"
        assert body["to_label"] == "Visakhapatnam Airport"

    def test_route_still_works_with_coordinates(self):
        with patch("ingestion.routing_client.fetch_routes", side_effect=self._mock_routes), \
             patch("services.route_pollution._aqi_at_point", side_effect=self._mock_aqi):
            r = client.post("/api/route/pollution-estimate", json={
                "from_lat": 17.7141, "from_lon": 83.3012,
                "to_lat": 17.7214,   "to_lon": 83.2245,
            })
        assert r.status_code == 200

    def test_missing_both_place_and_coords_returns_422(self):
        r = client.post("/api/route/pollution-estimate", json={
            "from_place": "RK Beach, Visakhapatnam",
            # to_place and to_lat/to_lon both missing
        })
        assert r.status_code == 422

    def test_same_place_returns_422(self):
        with patch("ingestion.geocoding_client.geocode", side_effect=self._mock_geocode):
            r = client.post("/api/route/pollution-estimate", json={
                "from_place": "RK Beach, Visakhapatnam",
                "to_place": "RK Beach, Visakhapatnam",
            })
        # Both geocode to same coords → same location check
        assert r.status_code == 422

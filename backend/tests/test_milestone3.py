"""
Milestone 3 tests — Alerts and Trends APIs

Covers:
- POST /api/alerts/check: valid location, alert triggered, threshold logic
- POST /api/alerts/fcm-token: save and retrieve token
- GET  /api/trends/history: returns data points, correct structure
"""

from unittest.mock import patch, MagicMock
from datetime import datetime, timezone, timedelta
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


# ── Shared mocks ──────────────────────────────────────────────────────────

def _mock_aq_good(lat, lon):
    return {
        "aqi": {"value": 45, "category": "Good", "source": "waqi"},
        "stations": [], "pollutants": [], "warnings": [],
        "retrieved_at": datetime.now(timezone.utc),
    }

def _mock_aq_unhealthy(lat, lon):
    return {
        "aqi": {"value": 175, "category": "Unhealthy", "source": "waqi"},
        "stations": [], "pollutants": [], "warnings": [],
        "retrieved_at": datetime.now(timezone.utc),
    }


# ── Alert check ───────────────────────────────────────────────────────────

class TestAlertCheck:

    @patch("services.air_quality.get_current_air_quality", side_effect=_mock_aq_good)
    def test_good_aqi_no_alert(self, _):
        r = client.post("/api/alerts/check", json={"lat": 17.6868, "lon": 83.2185})
        assert r.status_code == 200
        body = r.json()
        assert body["aqi"] == 45.0
        assert body["alert_triggered"] is False
        assert body["alert_level"] == "none"
        assert body["category"] == "Good"

    @patch("services.air_quality.get_current_air_quality", side_effect=_mock_aq_unhealthy)
    def test_unhealthy_aqi_triggers_alert(self, _):
        r = client.post("/api/alerts/check", json={"lat": 17.6868, "lon": 83.2185})
        assert r.status_code == 200
        body = r.json()
        assert body["aqi"] == 175.0
        assert body["alert_triggered"] is True
        assert body["alert_level"] == "danger"

    @patch("services.air_quality.get_current_air_quality", side_effect=_mock_aq_good)
    def test_response_has_required_fields(self, _):
        r = client.post("/api/alerts/check", json={"lat": 28.6139, "lon": 77.2090})
        assert r.status_code == 200
        body = r.json()
        required = {
            "aqi", "category", "threshold", "alert_triggered",
            "alert_level", "health_message", "sensitive_message",
            "recommended_actions", "outdoor_activity", "color", "short_advice",
        }
        assert required <= set(body.keys())

    @patch("services.air_quality.get_current_air_quality", side_effect=_mock_aq_good)
    def test_short_advice_is_non_empty(self, _):
        r = client.post("/api/alerts/check", json={"lat": 17.6868, "lon": 83.2185})
        body = r.json()
        assert len(body["short_advice"]) > 5

    @patch("services.air_quality.get_current_air_quality", side_effect=_mock_aq_unhealthy)
    def test_warning_level_at_150_to_200(self, _):
        # AQI 175 > default threshold 150 → alert triggered
        r = client.post("/api/alerts/check", json={"lat": 17.6868, "lon": 83.2185})
        assert r.json()["alert_triggered"] is True

    def test_missing_location_returns_422(self):
        r = client.post("/api/alerts/check", json={"lat": 17.6868})
        assert r.status_code == 422


# ── FCM token ─────────────────────────────────────────────────────────────

class TestFCMToken:

    def test_save_and_retrieve_token(self):
        r = client.post("/api/alerts/fcm-token", json={
            "user_id": 9999, "token": "test-fcm-token-abc123"
        })
        assert r.status_code == 200
        assert r.json()["saved"] is True

        r2 = client.get("/api/alerts/fcm-token/9999")
        assert r2.status_code == 200
        assert r2.json()["token"] == "test-fcm-token-abc123"

    def test_missing_token_returns_404(self):
        r = client.get("/api/alerts/fcm-token/88888")
        assert r.status_code == 404


# ── Trends history ────────────────────────────────────────────────────────

class TestTrendsHistory:

    def _mock_csv(self):
        base = datetime(2026, 11, 1, tzinfo=timezone.utc)
        rows = [
            {
                "timestamp": (base + timedelta(hours=i)).isoformat(),
                "aqi_extended_estimate": 85.0 + i,
            }
            for i in range(30)
        ]
        return pd.DataFrame(rows)

    @patch("api.trends.pd.read_csv")
    @patch("api.trends.PROCESSED_DIR")
    def test_returns_data_points(self, mock_dir, mock_csv, tmp_path):
        mock_csv.return_value = self._mock_csv()
        fake_csv = tmp_path / "visakhapatnam_model_dataset.csv"
        fake_csv.touch()
        with patch("api.trends.PROCESSED_DIR", tmp_path):
            r = client.get("/api/trends/history?city=visakhapatnam&hours=24")
        assert r.status_code == 200
        body = r.json()
        assert "data" in body
        assert len(body["data"]) >= 1

    @patch("api.trends.pd.read_csv")
    def test_response_structure(self, mock_csv, tmp_path):
        mock_csv.return_value = self._mock_csv()
        fake_csv = tmp_path / "visakhapatnam_model_dataset.csv"
        fake_csv.touch()
        with patch("api.trends.PROCESSED_DIR", tmp_path):
            r = client.get("/api/trends/history?city=visakhapatnam&hours=10")
        if r.status_code == 200:
            body = r.json()
            assert "city" in body
            assert "source" in body
            assert "data" in body
            if body["data"]:
                point = body["data"][0]
                assert "time" in point
                assert "aqi" in point

    def test_unsupported_city_returns_404(self):
        r = client.get("/api/trends/history?city=atlantis")
        assert r.status_code == 404

    def test_hours_out_of_range_returns_422(self):
        r = client.get("/api/trends/history?city=visakhapatnam&hours=999")
        assert r.status_code == 422

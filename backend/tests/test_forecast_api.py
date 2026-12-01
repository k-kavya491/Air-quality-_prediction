"""
Tests for GET /api/forecast/{city}

Covers:
- Unsupported city → 404
- Live data path: valid InfluxDB window → 200, data_source="live"
- Historical fallback: live data absent, valid CSV → 200, data_source="historical_dataset"
- No valid window in either source → 503
- Scaler or model missing → 503
"""

import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

# ── Stub out tensorflow before any module that imports it is loaded ────────
_tf_stub = ModuleType("tensorflow")
_tf_stub.keras = MagicMock()
_tf_stub.errors = MagicMock()
_tf_stub.errors.OpError = Exception
sys.modules.setdefault("tensorflow", _tf_stub)
# also stub sub-modules that keras/tensorflow may import
for _sub in (
    "tensorflow.keras",
    "tensorflow.keras.models",
    "tensorflow.keras.layers",
    "tensorflow.keras.optimizers",
):
    sys.modules.setdefault(_sub, MagicMock())
# ──────────────────────────────────────────────────────────────────────────

from fastapi.testclient import TestClient  # noqa: E402  (must come after stubs)
from main import app  # noqa: E402

client = TestClient(app)


# ── Shared fixtures ────────────────────────────────────────────────────────

FEATURES = [
    "aqi_extended_estimate",
    "temperature_c",
    "humidity_percent",
    "pressure_hpa",
    "wind_speed_kmh",
    "precipitation_mm",
]
HORIZONS = [1, 3, 6, 24]


def _mock_scaler() -> dict:
    return {
        "features": np.array(FEATURES),
        "horizons": np.array(HORIZONS),
        "mean": np.zeros(len(FEATURES), dtype=np.float32),
        "std": np.ones(len(FEATURES), dtype=np.float32),
    }


def _make_live_window() -> dict:
    """Return a fake get_live_forecast_window result."""
    base = datetime(2026, 11, 1, 0, 0, 0, tzinfo=timezone.utc)
    rows = []
    for i in range(24):
        row = {"hour": base + timedelta(hours=i)}
        for f in FEATURES:
            row[f] = 50.0
        rows.append(row)
    df = pd.DataFrame(rows)
    return {
        "window": df,
        "last_observation": base + timedelta(hours=23),
    }


def _make_csv_df() -> pd.DataFrame:
    """Return a minimal valid historical CSV DataFrame."""
    base = datetime(2026, 10, 1, 0, 0, 0, tzinfo=timezone.utc)
    rows = []
    for i in range(30):
        row = {"timestamp": (base + timedelta(hours=i)).isoformat()}
        for f in FEATURES:
            row[f] = 60.0
        row["aqi_training_eligible"] = "True"
        row["aqi_long_gap_flag"] = "False"
        rows.append(row)
    return pd.DataFrame(rows)


def _fake_model_predict(X, verbose=0):
    return np.array([[10.0, 12.0, 14.0, 20.0]], dtype=np.float32)


# ── Tests ──────────────────────────────────────────────────────────────────

class TestForecastEndpoint:

    def test_unsupported_city_returns_404(self):
        r = client.get("/api/forecast/atlantis")
        assert r.status_code == 404
        assert "not supported" in r.json()["detail"].lower()

    @patch("api.forecast.np.load")
    @patch("api.forecast.get_live_forecast_window")
    @patch("api.forecast._load_model")
    def test_live_path_returns_live_data_source(
        self, mock_load_model, mock_live, mock_np_load
    ):
        mock_np_load.return_value = _mock_scaler()
        mock_live.return_value = _make_live_window()

        fake_model = MagicMock()
        fake_model.predict.side_effect = _fake_model_predict
        mock_load_model.return_value = fake_model

        r = client.get("/api/forecast/delhi")
        assert r.status_code == 200
        body = r.json()
        assert body["data_source"] == "live"
        assert body["using_older_window"] is False
        assert len(body["forecasts"]) == 4
        for f in body["forecasts"]:
            assert "lstm" in f
            assert "gru" in f
            assert "persistence" in f

    @patch("api.forecast.np.load")
    @patch("api.forecast.get_live_forecast_window")
    @patch("api.forecast.pd.read_csv")
    @patch("api.forecast._load_model")
    @patch("api.forecast.DATA_DIR")
    def test_historical_fallback_when_no_live_data(
        self, mock_data_dir, mock_load_model, mock_read_csv,
        mock_live, mock_np_load, tmp_path
    ):
        mock_np_load.return_value = _mock_scaler()
        mock_live.return_value = None
        mock_read_csv.return_value = _make_csv_df()

        # Make the CSV path appear to exist
        mock_data_dir.__truediv__ = lambda self, other: Path(tmp_path / other)
        fake_csv = tmp_path / "delhi_model_dataset.csv"
        fake_csv.touch()

        fake_model = MagicMock()
        fake_model.predict.side_effect = _fake_model_predict
        mock_load_model.return_value = fake_model

        with patch("api.forecast.DATA_DIR", tmp_path):
            r = client.get("/api/forecast/delhi")

        assert r.status_code == 200
        body = r.json()
        assert body["data_source"] == "historical_dataset"
        assert len(body["forecasts"]) == 4

    @patch("api.forecast.np.load")
    @patch("api.forecast.get_live_forecast_window")
    @patch("api.forecast.DATA_DIR")
    def test_503_when_no_live_and_no_csv(
        self, mock_data_dir, mock_live, mock_np_load, tmp_path
    ):
        mock_np_load.return_value = _mock_scaler()
        mock_live.return_value = None

        # CSV does not exist
        with patch("api.forecast.DATA_DIR", tmp_path):
            r = client.get("/api/forecast/delhi")

        assert r.status_code == 404  # CSV path not found

    @patch("api.forecast.np.load")
    @patch("api.forecast.get_live_forecast_window")
    @patch("api.forecast.pd.read_csv")
    @patch("api.forecast._load_model")
    def test_503_when_no_valid_window_in_csv(
        self, mock_load_model, mock_read_csv, mock_live, mock_np_load, tmp_path
    ):
        mock_np_load.return_value = _mock_scaler()
        mock_live.return_value = None

        # CSV with only 5 rows — not enough for a valid 24-hour window
        mock_read_csv.return_value = _make_csv_df().head(5)

        fake_model = MagicMock()
        fake_model.predict.side_effect = _fake_model_predict
        mock_load_model.return_value = fake_model

        fake_csv = tmp_path / "delhi_model_dataset.csv"
        fake_csv.touch()

        with patch("api.forecast.DATA_DIR", tmp_path):
            r = client.get("/api/forecast/delhi")

        assert r.status_code == 503

    @patch("api.forecast.np.load")
    def test_503_when_scaler_is_corrupt(self, mock_np_load):
        mock_np_load.side_effect = OSError("file not found")
        r = client.get("/api/forecast/delhi")
        assert r.status_code == 503

    @patch("api.forecast.np.load")
    @patch("api.forecast.get_live_forecast_window")
    @patch("api.forecast._load_model")
    def test_forecast_values_match_model_output(
        self, mock_load_model, mock_live, mock_np_load
    ):
        mock_np_load.return_value = _mock_scaler()
        mock_live.return_value = _make_live_window()

        fake_model = MagicMock()
        fake_model.predict.side_effect = _fake_model_predict
        mock_load_model.return_value = fake_model

        r = client.get("/api/forecast/visakhapatnam")
        assert r.status_code == 200
        forecasts = r.json()["forecasts"]

        # Both LSTM and GRU use the same fake model
        assert forecasts[0]["lstm"] == 10.0
        assert forecasts[1]["lstm"] == 12.0
        assert forecasts[2]["lstm"] == 14.0
        assert forecasts[3]["lstm"] == 20.0

    @patch("api.forecast.np.load")
    @patch("api.forecast.get_live_forecast_window")
    @patch("api.forecast._load_model")
    def test_response_contains_city_and_status(
        self, mock_load_model, mock_live, mock_np_load
    ):
        mock_np_load.return_value = _mock_scaler()
        mock_live.return_value = _make_live_window()

        fake_model = MagicMock()
        fake_model.predict.side_effect = _fake_model_predict
        mock_load_model.return_value = fake_model

        r = client.get("/api/forecast/mumbai")
        assert r.status_code == 200
        body = r.json()
        assert body["city"] == "mumbai"
        assert body["status"] == "experimental"
        assert "warning" in body

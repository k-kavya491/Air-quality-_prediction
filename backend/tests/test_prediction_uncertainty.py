"""
Tests for services/prediction_uncertainty.py  (Task 8)

Covers:
- compute_interval(): returns required keys
- compute_interval(): lower_90 <= predicted <= upper_90
- compute_interval(): lower_90 >= 0 (AQI cannot be negative)
- compute_interval(): heuristic fallback when no residual data
- compute_interval(): empirical intervals when residuals provided
- add_uncertainty(): adds prediction_interval to each horizon dict
- add_uncertainty(): does not remove existing keys
- Interval width grows with horizon (heuristic path)
"""

import pytest
import numpy as np
from unittest.mock import patch

from services.prediction_uncertainty import compute_interval, add_uncertainty


# ── compute_interval() ────────────────────────────────────────────────────

class TestComputeInterval:

    def test_returns_required_keys(self):
        result = compute_interval(100.0, 1)
        required = {"predicted", "lower_90", "upper_90", "method", "coverage_level"}
        assert required <= set(result.keys())

    def test_lower_lte_predicted_lte_upper(self):
        for aqi in [25.0, 100.0, 200.0, 350.0]:
            for h in [1, 3, 6, 24]:
                r = compute_interval(aqi, h)
                assert r["lower_90"] <= r["predicted"] <= r["upper_90"], \
                    f"Failed for aqi={aqi}, h={h}: {r}"

    def test_lower_is_non_negative(self):
        # Even for low AQI, lower bound should not go below 0
        r = compute_interval(5.0, 1)
        assert r["lower_90"] >= 0.0

    def test_coverage_level_is_90_percent(self):
        r = compute_interval(100.0, 1)
        assert r["coverage_level"] == pytest.approx(0.90)

    def test_heuristic_fallback_when_no_residuals(self):
        with patch("services.prediction_uncertainty._get_residuals", return_value={}):
            r = compute_interval(100.0, 1)
        assert r["method"] == "heuristic"

    def test_heuristic_width_grows_with_horizon(self):
        with patch("services.prediction_uncertainty._get_residuals", return_value={}):
            r1  = compute_interval(100.0, 1)
            r24 = compute_interval(100.0, 24)
        width_1h  = r1["upper_90"]  - r1["lower_90"]
        width_24h = r24["upper_90"] - r24["lower_90"]
        assert width_24h > width_1h

    def test_empirical_method_when_residuals_available(self):
        # Provide synthetic residuals for horizon 1
        residuals = {1: np.array([-20.0] * 50 + [20.0] * 50)}
        with patch("services.prediction_uncertainty._get_residuals", return_value=residuals):
            r = compute_interval(100.0, 1)
        assert r["method"] == "empirical"

    def test_predicted_matches_input(self):
        r = compute_interval(142.5, 6)
        assert r["predicted"] == pytest.approx(142.5, abs=0.1)

    def test_zero_aqi_does_not_crash(self):
        r = compute_interval(0.0, 1)
        assert r["lower_90"] >= 0.0
        assert r["upper_90"] >= 0.0


# ── add_uncertainty() ─────────────────────────────────────────────────────

class TestAddUncertainty:

    def _forecasts(self):
        return [
            {"horizon_hours": 1,  "gru": 50.0,  "lstm": 52.0, "persistence": 49.0},
            {"horizon_hours": 3,  "gru": 85.0,  "lstm": 88.0, "persistence": 83.0},
            {"horizon_hours": 6,  "gru": 110.0, "lstm": 115.0, "persistence": 108.0},
            {"horizon_hours": 24, "gru": 140.0, "lstm": 145.0, "persistence": 138.0},
        ]

    def test_adds_prediction_interval_to_each_horizon(self):
        result = add_uncertainty(self._forecasts())
        for item in result:
            assert "prediction_interval" in item

    def test_prediction_interval_has_required_keys(self):
        result = add_uncertainty(self._forecasts())
        required = {"predicted", "lower_90", "upper_90", "method", "coverage_level"}
        for item in result:
            assert required <= set(item["prediction_interval"].keys())

    def test_original_keys_preserved(self):
        forecasts = self._forecasts()
        result = add_uncertainty(forecasts)
        for orig, enriched in zip(forecasts, result):
            assert enriched["horizon_hours"] == orig["horizon_hours"]
            assert enriched["gru"] == orig["gru"]
            assert enriched["lstm"] == orig["lstm"]
            assert enriched["persistence"] == orig["persistence"]

    def test_uses_gru_as_primary_model(self):
        forecast = [{"horizon_hours": 1, "gru": 100.0, "lstm": 200.0, "persistence": 90.0}]
        result = add_uncertainty(forecast, model_key="gru")
        assert result[0]["prediction_interval"]["predicted"] == pytest.approx(100.0, abs=0.1)

    def test_empty_list_returns_empty(self):
        assert add_uncertainty([]) == []

"""
Tests for services/health_advice.py  (Task 7)

Covers:
- classify(): correct category and color for each AQI breakpoint
- classify(): outdoor_activity and is_unhealthy_for_all flags
- classify(): AQI below 0 clamped to Good
- classify(): AQI above 500 returns Hazardous
- classify_forecast(): adds health_advice to each horizon dict
- classify_forecast(): correct keys in health_advice block
"""

import pytest
from services.health_advice import classify, classify_forecast, HealthAdvice


# ── classify() ────────────────────────────────────────────────────────────

class TestClassify:

    @pytest.mark.parametrize("aqi,expected_category", [
        (0,   "Good"),
        (25,  "Good"),
        (50,  "Good"),
        (51,  "Moderate"),
        (75,  "Moderate"),
        (100, "Moderate"),
        (101, "Unhealthy for Sensitive Groups"),
        (125, "Unhealthy for Sensitive Groups"),
        (150, "Unhealthy for Sensitive Groups"),
        (151, "Unhealthy"),
        (175, "Unhealthy"),
        (200, "Unhealthy"),
        (201, "Very Unhealthy"),
        (250, "Very Unhealthy"),
        (300, "Very Unhealthy"),
        (301, "Hazardous"),
        (400, "Hazardous"),
        (500, "Hazardous"),
        (600, "Hazardous"),
    ])
    def test_category_boundaries(self, aqi, expected_category):
        result = classify(aqi)
        assert result.category == expected_category

    @pytest.mark.parametrize("aqi,expected_outdoor", [
        (25,  "unrestricted"),
        (75,  "moderate"),
        (125, "limit"),
        (175, "avoid"),
        (250, "avoid"),
        (400, "avoid"),
    ])
    def test_outdoor_activity_flag(self, aqi, expected_outdoor):
        result = classify(aqi)
        assert result.outdoor_activity == expected_outdoor

    @pytest.mark.parametrize("aqi,expected", [
        (25,  False),
        (75,  False),
        (125, False),
        (151, True),
        (250, True),
        (400, True),
    ])
    def test_is_unhealthy_for_all_flag(self, aqi, expected):
        result = classify(aqi)
        assert result.is_unhealthy_for_all == expected

    def test_negative_aqi_treated_as_zero(self):
        result = classify(-10)
        assert result.category == "Good"
        assert result.aqi == 0.0

    def test_returns_health_advice_dataclass(self):
        result = classify(100)
        assert isinstance(result, HealthAdvice)

    def test_has_non_empty_messages(self):
        for aqi in [25, 75, 125, 175, 250, 400]:
            result = classify(aqi)
            assert len(result.health_message) > 10
            assert len(result.sensitive_message) > 10
            assert len(result.recommended_actions) >= 1

    def test_color_is_hex(self):
        for aqi in [25, 75, 125, 175, 250, 400]:
            result = classify(aqi)
            assert result.color.startswith("#")
            assert len(result.color) == 7


# ── classify_forecast() ───────────────────────────────────────────────────

class TestClassifyForecast:

    def _make_forecasts(self):
        return [
            {"horizon_hours": 1,  "lstm": 45.0,  "gru": 42.0,  "persistence": 44.0},
            {"horizon_hours": 3,  "lstm": 110.0, "gru": 105.0, "persistence": 108.0},
            {"horizon_hours": 6,  "lstm": 165.0, "gru": 160.0, "persistence": 162.0},
            {"horizon_hours": 24, "lstm": 220.0, "gru": 215.0, "persistence": 218.0},
        ]

    def test_adds_health_advice_to_each_horizon(self):
        result = classify_forecast(self._make_forecasts())
        assert len(result) == 4
        for item in result:
            assert "health_advice" in item

    def test_health_advice_has_required_keys(self):
        result = classify_forecast(self._make_forecasts())
        required = {
            "category", "color", "health_message",
            "sensitive_message", "recommended_actions",
            "outdoor_activity", "is_unhealthy_for_all",
        }
        for item in result:
            assert required <= set(item["health_advice"].keys())

    def test_categories_match_expected_aqi_values(self):
        result = classify_forecast(self._make_forecasts())
        assert result[0]["health_advice"]["category"] == "Good"
        assert result[1]["health_advice"]["category"] == "Unhealthy for Sensitive Groups"
        assert result[2]["health_advice"]["category"] == "Unhealthy"
        assert result[3]["health_advice"]["category"] == "Very Unhealthy"

    def test_original_forecast_keys_preserved(self):
        forecasts = self._make_forecasts()
        result = classify_forecast(forecasts)
        for orig, enriched in zip(forecasts, result):
            assert enriched["horizon_hours"] == orig["horizon_hours"]
            assert enriched["gru"] == orig["gru"]
            assert enriched["lstm"] == orig["lstm"]

    def test_empty_list_returns_empty(self):
        assert classify_forecast([]) == []

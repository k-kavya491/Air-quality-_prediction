
import pytest

from services import environment
from ingestion.errors import ExternalAPIError
from ingestion import traffic_client


def test_weather_failure_does_not_stop_other_providers(monkeypatch):
    monkeypatch.setattr(
        environment.air_quality,
        "get_current_air_quality",
        lambda lat, lon: {"aqi": 50},
    )

    def fail_weather(lat, lon):
        raise ExternalAPIError("Weather API unavailable")

    monkeypatch.setattr(environment.weather_client, "fetch_weather", fail_weather)
    monkeypatch.setattr(
        environment.traffic_client,
        "fetch_traffic",
        lambda lat, lon: {"current_speed_kmh": 30},
    )
    monkeypatch.setattr(
        environment,
        "store_environmental_reading",
        lambda data: None,
    )

    result = environment.get_current_environmental_data(17.6868, 83.2183)

    assert result["air_quality"] is not None
    assert result["traffic"] is not None
    assert any("Weather:" in warning for warning in result["warnings"])


def test_all_provider_failures_raise_no_environmental_data(monkeypatch):
    environment._cache = {}

    def fail_aqi(lat, lon):
        raise environment.air_quality.NoAirQualityData("AQI unavailable")

    def fail_weather(lat, lon):
        raise ExternalAPIError("Weather unavailable")

    def fail_traffic(lat, lon):
        raise ExternalAPIError("Traffic unavailable")

    monkeypatch.setattr(environment.air_quality, "get_current_air_quality", fail_aqi)
    monkeypatch.setattr(environment.weather_client, "fetch_weather", fail_weather)
    monkeypatch.setattr(environment.traffic_client, "fetch_traffic", fail_traffic)

    with pytest.raises(environment.NoEnvironmentalData):
        environment.get_current_environmental_data(17.6868, 83.2183)


def test_traffic_client_uses_cached_live_result_when_tomtom_fails(monkeypatch):
    monkeypatch.setattr(
        traffic_client.settings,
        "TOMTOM_API_KEY",
        "test-key",
    )
    traffic_client._traffic_cache = {}

    cached = {
        "current_speed_kmh": 32,
        "free_flow_speed_kmh": 45,
        "current_travel_time_seconds": 600,
        "free_flow_travel_time_seconds": 400,
        "confidence": 0.9,
        "road_closed": False,
        "functional_road_class": "FRC4",
        "observed_at": "2026-12-14T00:00:00+00:00",
        "source": "tomtom",
        "stale": False,
    }
    traffic_client._traffic_cache[(17.6868, 83.2183)] = cached

    class FailedResponse:
        status_code = 500

        def json(self):
            return {}

    monkeypatch.setattr(
        traffic_client.requests,
        "get",
        lambda *args, **kwargs: FailedResponse(),
    )

    result = traffic_client.fetch_traffic(17.6868, 83.2183)

    assert result["current_speed_kmh"] == 32
    assert result["stale"] is True

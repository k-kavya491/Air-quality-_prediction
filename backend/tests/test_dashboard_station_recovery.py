from datetime import datetime, timezone
from unittest.mock import patch

from core.cities import CITIES
from services.dashboard import _fetch_full_station


@patch("services.dashboard.waqi_client.fetch_station_feed")
def test_full_feed_recovers_station_with_missing_bounds_aqi(mock_feed):
    mock_feed.return_value = {
        "idx": 12443,
        "aqi": 145,
        "dominentpol": "pm25",
        "time": {"iso": "2026-12-14T06:00:00+00:00"},
        "city": {
            "name": "GVM Corporation, Visakhapatnam, India",
            "geo": [17.7200, 83.3000],
        },
        "iaqi": {"pm25": {"v": 145}},
    }

    station = _fetch_full_station(
        {"uid": 12443, "aqi": "-"},
        CITIES["visakhapatnam"],
        datetime(2026, 12, 14, 7, 0, tzinfo=timezone.utc),
    )

    assert station is not None
    assert station["uid"] == "12443"
    assert station["aqi"] == 145
    assert station["name"] == "GVM Corporation, Visakhapatnam, India"


@patch("services.dashboard.waqi_client.fetch_station_feed")
def test_full_feed_rejects_distant_station(mock_feed):
    mock_feed.return_value = {
        "idx": 10110,
        "aqi": 174,
        "time": {"iso": "2026-12-14T06:00:00+00:00"},
        "city": {
            "name": "Dr. Karni Singh Shooting Range, Delhi, Delhi, India",
            "geo": [28.4997, 77.2671],
        },
    }

    station = _fetch_full_station(
        {"uid": 10110, "aqi": "-"},
        CITIES["visakhapatnam"],
        datetime(2026, 12, 14, 7, 0, tzinfo=timezone.utc),
    )

    assert station is None

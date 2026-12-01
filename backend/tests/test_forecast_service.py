"""
Unit tests for services/forecast_service.py

Covers:
- Field mapping and unit conversion (_pivot_and_convert)
- Gap detection in _find_valid_window
- Missing feature handling
- Full happy-path through get_live_forecast_window (mocked InfluxDB)
- Insufficient data returns None
"""

from datetime import datetime, timezone, timedelta
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from services.forecast_service import (
    MODEL_FEATURES,
    LOOKBACK_HOURS,
    _pivot_and_convert,
    _find_valid_window,
    get_live_forecast_window,
)


# ── Helpers ────────────────────────────────────────────────────────────────

def _make_raw_df(n_hours: int = 24, start_hour: int = 0,
                 include_rainfall: bool = True,
                 gap_at: int | None = None) -> pd.DataFrame:
    """
    Build a raw long-format DataFrame as _query_city_readings would return.
    gap_at: if set, skip that hour index to create a gap.
    """
    base = datetime(2026, 11, 1, 0, 0, 0, tzinfo=timezone.utc)
    fields = {
        "aqi": 85.0,
        "temperature_c": 28.5,
        "humidity_percent": 65.0,
        "pressure_hpa": 1010.0,
        "wind_speed_mps": 5.0,  # 5 m/s → 18 km/h
    }
    if include_rainfall:
        fields["rainfall_mm"] = 1.2

    rows = []
    for i in range(n_hours):
        if gap_at is not None and i == gap_at:
            continue
        ts = base + timedelta(hours=start_hour + i)
        for field, value in fields.items():
            rows.append({"timestamp": ts, "field": field, "value": value})

    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return df


# ── _pivot_and_convert ─────────────────────────────────────────────────────

class TestPivotAndConvert:
    def test_wind_converted_to_kmh(self):
        raw = _make_raw_df(n_hours=1)
        result = _pivot_and_convert(raw)
        assert "wind_speed_kmh" in result.columns
        assert "wind_speed_mps" not in result.columns
        assert abs(result["wind_speed_kmh"].iloc[0] - 5.0 * 3.6) < 0.01

    def test_aqi_renamed_to_aqi_extended_estimate(self):
        raw = _make_raw_df(n_hours=1)
        result = _pivot_and_convert(raw)
        assert "aqi_extended_estimate" in result.columns
        assert "aqi" not in result.columns

    def test_rainfall_renamed_to_precipitation_mm(self):
        raw = _make_raw_df(n_hours=1, include_rainfall=True)
        result = _pivot_and_convert(raw)
        assert "precipitation_mm" in result.columns

    def test_missing_rainfall_defaults_to_zero(self):
        raw = _make_raw_df(n_hours=1, include_rainfall=False)
        result = _pivot_and_convert(raw)
        assert "precipitation_mm" in result.columns
        assert result["precipitation_mm"].iloc[0] == 0.0

    def test_sorted_by_hour(self):
        raw = _make_raw_df(n_hours=5)
        # Shuffle the raw rows
        raw = raw.sample(frac=1, random_state=42).reset_index(drop=True)
        result = _pivot_and_convert(raw)
        hours = result["hour"].tolist()
        assert hours == sorted(hours)


# ── _find_valid_window ─────────────────────────────────────────────────────

class TestFindValidWindow:
    def _make_hourly(self, n: int = 30, gap_at: int | None = None,
                     nan_at: int | None = None) -> pd.DataFrame:
        base = datetime(2026, 11, 1, 0, 0, 0, tzinfo=timezone.utc)
        rows = []
        for i in range(n):
            if gap_at is not None and i == gap_at:
                continue
            ts = base + timedelta(hours=i)
            row = {"hour": ts}
            for feature in MODEL_FEATURES:
                row[feature] = 50.0
            if nan_at is not None and i == nan_at:
                row["aqi_extended_estimate"] = float("nan")
            rows.append(row)
        return pd.DataFrame(rows)

    def test_returns_24_rows_on_valid_data(self):
        hourly = self._make_hourly(n=30)
        window = _find_valid_window(hourly)
        assert window is not None
        assert len(window) == LOOKBACK_HOURS

    def test_returns_none_when_fewer_than_24_rows(self):
        hourly = self._make_hourly(n=20)
        assert _find_valid_window(hourly) is None

    def test_returns_none_when_gap_breaks_all_windows(self):
        # With only 24 rows and a gap at position 5, no valid window exists.
        hourly = self._make_hourly(n=24, gap_at=5)
        assert _find_valid_window(hourly) is None

    def test_uses_most_recent_valid_window_when_gap_exists(self):
        # 30 rows with a gap at index 3 — the last 24 consecutive rows
        # (indices 6–29) should be returned.
        hourly = self._make_hourly(n=30, gap_at=3)
        window = _find_valid_window(hourly)
        assert window is not None
        assert len(window) == LOOKBACK_HOURS

    def test_returns_none_when_nan_in_all_windows(self):
        # NaN at index 5 of exactly 24 rows.
        hourly = self._make_hourly(n=24, nan_at=5)
        assert _find_valid_window(hourly) is None

    def test_returns_none_when_missing_feature_column(self):
        hourly = self._make_hourly(n=24)
        hourly = hourly.drop(columns=["pressure_hpa"])
        assert _find_valid_window(hourly) is None


# ── get_live_forecast_window ───────────────────────────────────────────────

class TestGetLiveForecastWindow:
    def _make_valid_raw(self) -> pd.DataFrame:
        return _make_raw_df(n_hours=LOOKBACK_HOURS, include_rainfall=True)

    def test_returns_window_dict_when_data_sufficient(self):
        raw = self._make_valid_raw()
        with patch(
            "services.forecast_service._query_city_readings",
            return_value=raw,
        ):
            result = get_live_forecast_window("delhi")

        assert result is not None
        assert "window" in result
        assert "last_observation" in result
        assert len(result["window"]) == LOOKBACK_HOURS

    def test_window_contains_all_model_features(self):
        raw = self._make_valid_raw()
        with patch(
            "services.forecast_service._query_city_readings",
            return_value=raw,
        ):
            result = get_live_forecast_window("delhi")

        assert result is not None
        for feature in MODEL_FEATURES:
            assert feature in result["window"].columns

    def test_returns_none_when_influxdb_raises(self):
        with patch(
            "services.forecast_service._query_city_readings",
            side_effect=Exception("InfluxDB connection refused"),
        ):
            result = get_live_forecast_window("delhi")

        assert result is None

    def test_returns_none_when_empty_dataframe(self):
        with patch(
            "services.forecast_service._query_city_readings",
            return_value=pd.DataFrame(),
        ):
            result = get_live_forecast_window("delhi")

        assert result is None

    def test_returns_none_when_insufficient_hours(self):
        raw = _make_raw_df(n_hours=10)
        with patch(
            "services.forecast_service._query_city_readings",
            return_value=raw,
        ):
            result = get_live_forecast_window("delhi")

        assert result is None

    def test_last_observation_is_timezone_aware(self):
        raw = self._make_valid_raw()
        with patch(
            "services.forecast_service._query_city_readings",
            return_value=raw,
        ):
            result = get_live_forecast_window("delhi")

        assert result is not None
        assert result["last_observation"].tzinfo is not None

    def test_wind_values_are_converted_to_kmh(self):
        raw = self._make_valid_raw()
        with patch(
            "services.forecast_service._query_city_readings",
            return_value=raw,
        ):
            result = get_live_forecast_window("delhi")

        assert result is not None
        # 5 m/s × 3.6 = 18 km/h
        wind_values = result["window"]["wind_speed_kmh"].values
        assert np.allclose(wind_values, 18.0, atol=0.01)

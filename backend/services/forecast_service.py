"""
Live forecast window retrieval from InfluxDB.

Queries the last LOOKBACK_HOURS * SEARCH_MULTIPLIER hours of
environmental_readings for a city, maps InfluxDB field names to the
model's feature names, converts units, and validates that a complete
24-consecutive-hour window exists.

Field mapping
─────────────
InfluxDB field      → model feature
─────────────────────────────────────
aqi                 → aqi_extended_estimate
temperature_c       → temperature_c          (unchanged)
humidity_percent    → humidity_percent        (unchanged)
pressure_hpa        → pressure_hpa           (unchanged)
wind_speed_mps      → wind_speed_kmh         (× 3.6)
rainfall_mm         → precipitation_mm       (renamed only)
"""

from __future__ import annotations

import logging
from datetime import timezone

import numpy as np
import pandas as pd

from core.cities import CITIES
from db.influx_client import client
from core.config import settings

logger = logging.getLogger(__name__)

# How many recent hours to pull from InfluxDB when searching for a window.
# 72 h gives enough headroom to find 24 consecutive complete hours even
# when the scheduler misses a few cycles.
LOOKBACK_HOURS = 24
SEARCH_WINDOW_HOURS = 72

# Model feature order must match training exactly.
MODEL_FEATURES = [
    "aqi_extended_estimate",
    "temperature_c",
    "humidity_percent",
    "pressure_hpa",
    "wind_speed_kmh",
    "precipitation_mm",
]

# Required InfluxDB fields to constitute a "complete" hour.
REQUIRED_INFLUX_FIELDS = {
    "aqi",
    "temperature_c",
    "humidity_percent",
    "pressure_hpa",
    "wind_speed_mps",
}


def _query_city_readings(city_key: str) -> pd.DataFrame:
    """
    Pull the last SEARCH_WINDOW_HOURS of environmental_readings from
    InfluxDB for the given city center and return a flat DataFrame with
    one row per (hour, field).
    """
    city = CITIES[city_key]
    lat, lon = city["center"]
    location_key = f"{float(lat):.4f},{float(lon):.4f}"

    # Visakhapatnam has two recorded location keys; handle both variants.
    alt_lat, alt_lon = lat, lon
    if city_key == "visakhapatnam":
        # Secondary key recorded by earlier scheduler runs
        alt_location_key = f"{float(17.6868):.4f},{float(83.2183):.4f}"
    else:
        alt_location_key = location_key

    flux = f"""
from(bucket: "{settings.INFLUX_BUCKET}")
  |> range(start: -{SEARCH_WINDOW_HOURS}h)
  |> filter(fn: (r) => r._measurement == "environmental_readings")
  |> filter(fn: (r) =>
      r.location_key == "{location_key}" or
      r.location_key == "{alt_location_key}"
  )
  |> filter(fn: (r) =>
      r._field == "aqi" or
      r._field == "temperature_c" or
      r._field == "humidity_percent" or
      r._field == "pressure_hpa" or
      r._field == "wind_speed_mps" or
      r._field == "rainfall_mm"
  )
"""

    tables = client.query_api().query(flux)

    rows = []
    for table in tables:
        for record in table.records:
            rows.append({
                "timestamp": record.get_time(),
                "field": record.get_field(),
                "value": record.get_value(),
            })

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return df


def _pivot_and_convert(df: pd.DataFrame) -> pd.DataFrame:
    """
    Pivot field rows into hourly columns, apply unit conversions, and
    rename columns to match the model's expected feature names.
    """
    df = df.copy()
    df["hour"] = df["timestamp"].dt.floor("h")

    hourly = (
        df.pivot_table(
            index="hour",
            columns="field",
            values="value",
            aggfunc="mean",
        )
        .reset_index()
        .rename_axis(None, axis=1)
    )

    # Rename and convert to model features
    rename_map = {
        "aqi": "aqi_extended_estimate",
        "rainfall_mm": "precipitation_mm",
    }
    hourly = hourly.rename(columns=rename_map)

    # wind: m/s → km/h
    if "wind_speed_mps" in hourly.columns:
        hourly["wind_speed_kmh"] = hourly["wind_speed_mps"] * 3.6
        hourly = hourly.drop(columns=["wind_speed_mps"])

    # precipitation_mm may be absent if rainfall was never recorded
    if "precipitation_mm" not in hourly.columns:
        hourly["precipitation_mm"] = 0.0

    hourly = hourly.sort_values("hour").reset_index(drop=True)
    return hourly


def _find_valid_window(hourly: pd.DataFrame) -> pd.DataFrame | None:
    """
    Search backward through hourly rows for the most recent 24-row
    window where:
      - all timestamps are consecutive (1-hour gaps)
      - all 6 model features are finite
    Returns the 24-row window DataFrame, or None if none found.
    """
    if len(hourly) < LOOKBACK_HOURS:
        return None

    missing_features = [f for f in MODEL_FEATURES if f not in hourly.columns]
    if missing_features:
        logger.warning("Live data missing features: %s", missing_features)
        return None

    for end in range(len(hourly), LOOKBACK_HOURS - 1, -1):
        window = hourly.iloc[end - LOOKBACK_HOURS:end].copy()

        # Consecutive hours check
        gaps = window["hour"].diff().dropna()
        if not gaps.eq(pd.Timedelta(hours=1)).all():
            continue

        # All model features must be finite
        values = window[MODEL_FEATURES].to_numpy(dtype=np.float32)
        if not np.isfinite(values).all():
            continue

        return window

    return None


def get_live_forecast_window(city_key: str) -> dict | None:
    """
    Public API: return a dict with keys ``window`` (24-row DataFrame with
    model features + hour column) and ``last_observation`` (UTC datetime),
    or None if live data is insufficient.
    """
    try:
        raw = _query_city_readings(city_key)
    except Exception as exc:
        logger.warning("InfluxDB query failed for %s: %s", city_key, exc)
        return None

    if raw.empty:
        logger.info("No live InfluxDB data for %s", city_key)
        return None

    hourly = _pivot_and_convert(raw)
    window = _find_valid_window(hourly)

    if window is None:
        logger.info(
            "No valid 24-hour live window for %s (%d hourly rows available)",
            city_key,
            len(hourly),
        )
        return None

    last_obs = window["hour"].iloc[-1]
    # Ensure timezone-aware
    if last_obs.tzinfo is None:
        last_obs = last_obs.replace(tzinfo=timezone.utc)

    return {
        "window": window,
        "last_observation": last_obs,
    }

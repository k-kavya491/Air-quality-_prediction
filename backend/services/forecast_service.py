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

    Strategy:
    1. Try to find a full 24-consecutive-hour window from InfluxDB.
    2. If not enough live hours, pad the beginning with the latest CSV data
       so the window is always current (ends at the most recent live reading).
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
    hourly = hourly.sort_values("hour").reset_index(drop=True)

    # Check if all model features present
    missing = [f for f in MODEL_FEATURES if f not in hourly.columns]
    if missing:
        logger.info("Missing features in live data for %s: %s", city_key, missing)
        return None

    # Try a full 24h consecutive window first
    window = _find_valid_window(hourly)
    if window is not None:
        last_obs = window["hour"].iloc[-1]
        if last_obs.tzinfo is None:
            last_obs = last_obs.replace(tzinfo=timezone.utc)
        return {"window": window, "last_observation": last_obs}

    # ── Hybrid: pad with latest CSV data ──────────────────────────────────
    # Only proceed if we have at least 3 hours of valid live data
    live_valid = hourly.dropna(subset=MODEL_FEATURES)
    if len(live_valid) < 3:
        logger.info("Only %d valid live hours for %s — not enough to hybrid", len(live_valid), city_key)
        return None

    try:
        from pathlib import Path
        import pandas as pd_csv
        import numpy as np_hyb
        BASE = Path(__file__).resolve().parent.parent
        csv_path = BASE / "data" / "processed" / f"{city_key}_model_dataset.csv"
        if not csv_path.exists():
            return None

        csv_df = pd_csv.read_csv(csv_path)
        csv_df["timestamp"] = pd_csv.to_datetime(csv_df["timestamp"], utc=True, errors="coerce")
        csv_df = csv_df.dropna(subset=["timestamp"] + MODEL_FEATURES)
        csv_df = csv_df.sort_values("timestamp")
        csv_df["hour"] = csv_df["timestamp"].dt.floor("h")

        # We need LOOKBACK_HOURS total — use live for the most recent n hours,
        # CSV for the remaining (LOOKBACK_HOURS - n) hours before that
        n_live = min(len(live_valid), LOOKBACK_HOURS)
        n_csv  = LOOKBACK_HOURS - n_live

        live_tail  = live_valid.tail(n_live)[["hour"] + MODEL_FEATURES].copy()
        live_start = live_tail["hour"].iloc[0]

        # CSV rows just before the live window starts
        csv_before = csv_df[csv_df["hour"] < live_start][["hour"] + MODEL_FEATURES].copy()
        csv_before = csv_before.tail(n_csv)

        if len(csv_before) < n_csv:
            logger.info("Not enough CSV data to pad for %s", city_key)
            return None

        combined = pd_csv.concat([csv_before, live_tail], ignore_index=True)
        combined = combined.sort_values("hour").reset_index(drop=True)

        # Validate the combined window
        values = combined[MODEL_FEATURES].to_numpy(dtype=float)
        if not np_hyb.isfinite(values).all():
            return None

        last_obs = combined["hour"].iloc[-1]
        if hasattr(last_obs, "tzinfo") and last_obs.tzinfo is None:
            last_obs = last_obs.replace(tzinfo=timezone.utc)

        logger.info("Hybrid window built for %s: %d CSV + %d live rows", city_key, n_csv, n_live)
        return {"window": combined, "last_observation": last_obs}

    except Exception as exc:
        logger.warning("Hybrid window failed for %s: %s", city_key, exc)
        return None

"""
Live Forecast Readiness Check

Queries InfluxDB for the last 30 days of environmental_readings,
maps records back to city centres, checks for 24 consecutive complete
hours, and verifies that the available fields are compatible with the
trained model's expected feature list.

Run from the backend directory:
    python check_live_forecast_readiness.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from db.influx_client import client

# ── City centre coordinates ────────────────────────────────────────────────
CITIES = {
    "visakhapatnam": [(17.6868, 83.2185), (17.6868, 83.2183)],
    "hyderabad":     [(17.3850, 78.4867)],
    "delhi":         [(28.6139, 77.2090)],
    "mumbai":        [(19.0760, 72.8777)],
    "chennai":       [(13.0827, 80.2707)],
    "bengaluru":     [(12.9716, 77.5946)],
    "kolkata":       [(22.5726, 88.3639)],
}

# Fields that must be present for a "complete" hourly row
REQUIRED_INFLUX_FIELDS = [
    "aqi",
    "temperature_c",
    "humidity_percent",
    "pressure_hpa",
    "wind_speed_mps",
]

# Model feature list and unit-conversion map  (matches forecast_service.py)
MODEL_FEATURES = [
    "aqi_extended_estimate",
    "temperature_c",
    "humidity_percent",
    "pressure_hpa",
    "wind_speed_kmh",
    "precipitation_mm",
]

# InfluxDB field → model feature (after any unit conversion)
FIELD_TO_MODEL = {
    "aqi":           "aqi_extended_estimate",
    "temperature_c": "temperature_c",
    "humidity_percent": "humidity_percent",
    "pressure_hpa":  "pressure_hpa",
    "wind_speed_mps": "wind_speed_kmh",   # converted ×3.6
    "rainfall_mm":   "precipitation_mm",  # renamed only
}

SCALER_PATH = Path(__file__).resolve().parent / "data" / "ml_ready" / "feature_scaler.npz"
LOOKBACK = 24


# ── Query ──────────────────────────────────────────────────────────────────
query = """
from(bucket: "aqi_readings")
  |> range(start: -30d)
  |> filter(fn: (r) =>
      r._measurement == "environmental_readings"
  )
"""

try:
    tables = client.query_api().query(query)
except Exception as exc:
    print(f"ERROR: Could not query InfluxDB: {exc}")
    sys.exit(1)

records = []
for table in tables:
    for record in table.records:
        field = record.get_field()
        if field not in list(FIELD_TO_MODEL.keys()):
            continue

        location = record.values.get("location_key", "")
        try:
            lat, lon = map(float, location.split(","))
        except (ValueError, AttributeError):
            continue

        city = None
        for name, coordinates in CITIES.items():
            if any(
                abs(lat - city_lat) < 0.0001 and abs(lon - city_lon) < 0.0001
                for city_lat, city_lon in coordinates
            ):
                city = name
                break

        if city is None:
            continue

        records.append({
            "city":      city,
            "timestamp": record.get_time(),
            "field":     field,
            "value":     record.get_value(),
        })

if not records:
    print("No live observations found in InfluxDB for the last 30 days.")
    sys.exit(0)

df = pd.DataFrame(records)
df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
df["hour"] = df["timestamp"].dt.floor("h")

hourly = (
    df.pivot_table(
        index=["city", "hour"],
        columns="field",
        values="value",
        aggfunc="mean",
    )
    .reset_index()
    .rename_axis(None, axis=1)
)

# ── Model compatibility check ──────────────────────────────────────────────
print("\nMODEL COMPATIBILITY CHECK")
print("-" * 60)

scaler_ok = False
scaler_features = []
if SCALER_PATH.exists():
    try:
        scaler = np.load(SCALER_PATH)
        scaler_features = scaler["features"].tolist()
        scaler_horizons = scaler["horizons"].tolist()
        if scaler_features == MODEL_FEATURES:
            print("Scaler feature list:   MATCHES model features")
            scaler_ok = True
        else:
            print("Scaler feature list:   MISMATCH")
            print("  Expected:", MODEL_FEATURES)
            print("  Found:   ", scaler_features)
    except Exception as exc:
        print(f"Scaler load failed: {exc}")
else:
    print("Scaler file not found:", SCALER_PATH)

# Check that every required InfluxDB field, after conversion, produces a
# model feature that the scaler knows about.
print("\nField mapping compatibility:")
all_mappings_ok = True
for influx_field, model_feature in FIELD_TO_MODEL.items():
    if influx_field in ("rainfall_mm",):
        # Optional field — model defaults to 0.0 when absent
        status = "OK (optional, defaults to 0.0)"
    elif model_feature in scaler_features:
        status = "OK"
    else:
        status = "MISSING from scaler"
        all_mappings_ok = False
    print(f"  {influx_field:25s} → {model_feature:30s}  {status}")

if scaler_ok and all_mappings_ok:
    print("\nModel compatibility:    VERIFIED ✓")
else:
    print("\nModel compatibility:    NOT VERIFIED ✗")

# ── Per-city readiness check ───────────────────────────────────────────────
print("\n\nLIVE FORECAST READINESS")
print("-" * 60)

for city in CITIES:
    city_df = hourly[hourly["city"] == city].sort_values("hour")

    if city_df.empty:
        print(f"\n{city}: NOT READY — no observations in InfluxDB")
        continue

    complete = city_df.dropna(subset=REQUIRED_INFLUX_FIELDS)
    hours = set(complete["hour"])
    latest = complete["hour"].max() if not complete.empty else None

    # Check for 24 consecutive complete hours ending at latest
    consecutive = False
    if latest is not None:
        expected = pd.date_range(
            end=latest, periods=LOOKBACK, freq="h", tz="UTC"
        )
        consecutive = all(h in hours for h in expected)

    # Detailed readiness
    has_rainfall = "rainfall_mm" in city_df.columns and city_df["rainfall_mm"].notna().any()

    print(f"\nCity:                  {city}")
    print(f"Observed hours:        {len(city_df)}")
    print(f"Complete hours:        {len(complete)}")
    print(f"Latest complete hour:  {latest}")
    print(f"24 consecutive hours:  {consecutive}")
    print(f"Rainfall field:        {'present' if has_rainfall else 'absent (will use 0.0)'}")

    if consecutive and scaler_ok and all_mappings_ok:
        print("Coverage:              READY ✓")
        print("Model compatibility:   VERIFIED ✓")
    elif consecutive:
        print("Coverage:              READY ✓")
        print("Model compatibility:   NOT VERIFIED ✗")
    else:
        print("Coverage:              NOT READY ✗")
        if complete.empty:
            print("  Reason: no rows have all required fields")
        else:
            # Show the gap
            recent = sorted(hours)[-LOOKBACK:] if len(hours) >= LOOKBACK else sorted(hours)
            gaps = [
                (recent[i], recent[i + 1])
                for i in range(len(recent) - 1)
                if recent[i + 1] - recent[i] > pd.Timedelta(hours=1)
            ]
            if gaps:
                print(f"  Largest gap: {gaps[-1][0]} → {gaps[-1][1]}")

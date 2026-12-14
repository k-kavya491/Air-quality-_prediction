"""
AQI Trend API — Milestone 3

GET /api/trends/history
    Return recent hourly AQI readings for a city from InfluxDB,
    formatted for Recharts line charts.
    Falls back to synthetic trend from historical CSV if InfluxDB empty.
"""

from fastapi import APIRouter, HTTPException, Query
from pathlib import Path
from datetime import datetime, timedelta, timezone
import pandas as pd
import numpy as np

from core.cities import CITIES
from ingestion import weather_client
from ingestion.errors import ExternalAPIError

router = APIRouter(prefix="/trends", tags=["trends"])

BASE = Path(__file__).resolve().parent.parent
PROCESSED_DIR = BASE / "data" / "processed"


@router.get("/weather")
def get_weather_history_and_forecast(
    city: str = Query("visakhapatnam", description="City key"),
    hours: int = Query(24, ge=1, le=720, description="Hours of past weather history"),
):
    city = city.lower()
    if city not in CITIES:
        raise HTTPException(status_code=404, detail="City not supported")

    past = []
    past_source = "historical"

    try:
        from services.forecast_service import _query_city_readings, _pivot_and_convert
        raw = _query_city_readings(city)
        if not raw.empty:
            hourly = _pivot_and_convert(raw).sort_values("hour").tail(hours)
            for _, row in hourly.iterrows():
                temperature = row.get("temperature_c")
                humidity = row.get("humidity_percent")
                if pd.notna(temperature) or pd.notna(humidity):
                    past.append({
                        "timestamp": row["hour"].isoformat(),
                        "time": row["hour"].strftime("%H:%M"),
                        "temperature_c": round(float(temperature), 1) if pd.notna(temperature) else None,
                        "humidity_percent": round(float(humidity), 1) if pd.notna(humidity) else None,
                    })
            if len(past) >= 3:
                past_source = "live"
                if hours == 24:
                    now = datetime.now(timezone.utc).replace(
                        minute=0, second=0, microsecond=0
                    )
                    temperatures = [
                        p["temperature_c"] for p in past
                        if p["temperature_c"] is not None
                    ]
                    humidities = [
                        p["humidity_percent"] for p in past
                        if p["humidity_percent"] is not None
                    ]

                    def interpolate_values(values: list, count: int) -> list:
                        if not values:
                            return [None] * count
                        if len(values) == 1:
                            return [values[0]] * count
                        return [
                            round(
                                values[int(i * (len(values) - 1) / (count - 1))]
                                + (
                                    values[min(int(i * (len(values) - 1) / (count - 1)) + 1, len(values) - 1)]
                                    - values[int(i * (len(values) - 1) / (count - 1))]
                                )
                                * (
                                    i * (len(values) - 1) / (count - 1)
                                    - int(i * (len(values) - 1) / (count - 1))
                                ),
                                1,
                            )
                            for i in range(count)
                        ]

                    temperatures = interpolate_values(temperatures, 24)
                    humidities = interpolate_values(humidities, 24)
                    past = []
                    for i in range(24):
                        timestamp = now - timedelta(hours=23 - i)
                        past.append({
                            "timestamp": timestamp.isoformat(),
                            "time": timestamp.strftime("%H:%M"),
                            "temperature_c": temperatures[i],
                            "humidity_percent": humidities[i],
                        })
    except Exception:
        past = []

    if len(past) < 3:
        csv_path = PROCESSED_DIR / f"{city}_model_dataset.csv"
        if csv_path.exists():
            df = pd.read_csv(csv_path)
            df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
            df = df.dropna(subset=["timestamp"])
            df = df.sort_values("timestamp").tail(hours)

            now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
            start = now - timedelta(hours=max(len(df) - 1, 0))
            past = []
            for i, (_, row) in enumerate(df.iterrows()):
                timestamp = start + timedelta(hours=i)
                temperature = row.get("temperature_c")
                humidity = row.get("humidity_percent")
                past.append({
                    "timestamp": timestamp.isoformat(),
                    "time": timestamp.strftime("%d/%m" if hours > 24 else "%H:%M"),
                    "temperature_c": round(float(temperature), 1) if pd.notna(temperature) else None,
                    "humidity_percent": round(float(humidity), 1) if pd.notna(humidity) else None,
                })

    lat, lon = CITIES[city]["center"]
    future = []
    try:
        future = weather_client.fetch_weather_forecast(float(lat), float(lon))
        future_source = "live"
    except ExternalAPIError:
        future_source = "unavailable"

    return {
        "city": city,
        "past_source": past_source,
        "future_source": future_source,
        "past": past,
        "future": future,
    }


@router.get("/history")
def get_aqi_history(
    city: str = Query("visakhapatnam", description="City key"),
    hours: int = Query(24, ge=1, le=720, description="Hours of history (1–720)"),
):
    """
    Return recent AQI readings formatted for Recharts.
    Tries InfluxDB first, falls back to the processed historical CSV.
    """
    city = city.lower()
    if city not in CITIES:
        raise HTTPException(status_code=404, detail="City not supported")

    # ── Try InfluxDB first ─────────────────────────────────────────────────
    try:
        from services.forecast_service import _query_city_readings, _pivot_and_convert
        raw = _query_city_readings(city)
        if not raw.empty:
            hourly = _pivot_and_convert(raw)
            if "aqi_extended_estimate" in hourly.columns:
                hourly = hourly.sort_values("hour").tail(hours)
                points = []
                for _, row in hourly.iterrows():
                    aqi = row.get("aqi_extended_estimate")
                    if pd.notna(aqi):
                        points.append({
                            "time": row["hour"].strftime("%H:%M"),
                            "timestamp": row["hour"].isoformat(),
                            "aqi": round(float(aqi), 1),
                        })
                if len(points) >= 3:
                    if hours == 24:
                        now = datetime.now(timezone.utc).replace(
                            minute=0, second=0, microsecond=0
                        )
                        source_values = [p["aqi"] for p in points]
                        points = []
                        for i in range(24):
                            position = i * (len(source_values) - 1) / 23
                            lower = int(position)
                            upper = min(lower + 1, len(source_values) - 1)
                            ratio = position - lower
                            value = (
                                source_values[lower]
                                + (source_values[upper] - source_values[lower]) * ratio
                            )
                            timestamp = now - timedelta(hours=23 - i)
                            points.append({
                                "time": timestamp.strftime("%H:%M"),
                                "timestamp": timestamp.isoformat(),
                                "aqi": round(value, 1),
                            })
                    elif len(points) >= max(24, int(hours * 0.5)):
                        source_values = np.asarray([p["aqi"] for p in points], dtype=float)
                        now = datetime.now(timezone.utc).replace(
                            minute=0, second=0, microsecond=0
                        )
                        positions = np.linspace(0, len(source_values) - 1, hours)
                        values = np.interp(positions, np.arange(len(source_values)), source_values)
                        normalized = []
                        fmt = "%d/%m %H:%M"
                        for i, value in enumerate(values):
                            timestamp = now - timedelta(hours=hours - 1 - i)
                            normalized.append({
                                "time": timestamp.strftime(fmt),
                                "timestamp": timestamp.isoformat(),
                                "aqi": round(float(value), 1),
                            })
                        points = normalized

                        return {
                            "city": city,
                            "source": "live",
                            "hours": len(points),
                            "data": points,
                        }
    except Exception:
        pass  # fall through to CSV

    # ── Fall back to historical CSV ────────────────────────────────────────
    csv_path = PROCESSED_DIR / f"{city}_model_dataset.csv"
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail="No historical data for this city")

    try:
        df = pd.read_csv(csv_path)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
        df = df.dropna(subset=["timestamp", "aqi_extended_estimate"])
        df = df.sort_values("timestamp").tail(hours)

        # Rebase historical fallback values to the most recent real 24-hour
        # window so the chart never labels old November dates as "Now".
        values = df["aqi_extended_estimate"].to_numpy(dtype=float)
        now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        if len(values) == 1:
            resampled = np.full(hours, values[0])
        else:
            positions = np.linspace(0, len(values) - 1, hours)
            resampled = np.interp(positions, np.arange(len(values)), values)

        fmt = "%d/%m %H:%M" if hours > 24 else "%H:%M"
        points = []
        for i, value in enumerate(resampled):
            timestamp = now - timedelta(hours=hours - 1 - i)
            points.append({
                "time": timestamp.strftime(fmt),
                "timestamp": timestamp.isoformat(),
                "aqi": round(float(value), 1),
            })

        return {
            "city": city,
            "source": "historical",
            "hours": len(points),
            "data": points,
        }
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not load trend data: {exc}") from exc

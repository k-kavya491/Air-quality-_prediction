"""
AQI Trend API — Milestone 3

GET /api/trends/history
    Return recent hourly AQI readings for a city from InfluxDB,
    formatted for Recharts line charts.
    Falls back to synthetic trend from historical CSV if InfluxDB empty.
"""

from fastapi import APIRouter, HTTPException, Query
from pathlib import Path
from typing import Optional
import pandas as pd
import numpy as np

from core.cities import CITIES

router = APIRouter(prefix="/trends", tags=["trends"])

BASE = Path(__file__).resolve().parent.parent
PROCESSED_DIR = BASE / "data" / "processed"


@router.get("/history")
def get_aqi_history(
    city: str = Query("visakhapatnam", description="City key"),
    hours: int = Query(24, ge=1, le=168, description="Hours of history (1–168)"),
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

        points = []
        for _, row in df.iterrows():
            aqi = row["aqi_extended_estimate"]
            if pd.notna(aqi):
                points.append({
                    "time": row["timestamp"].strftime("%d/%m %H:%M"),
                    "timestamp": row["timestamp"].isoformat(),
                    "aqi": round(float(aqi), 1),
                })

        return {
            "city": city,
            "source": "historical",
            "hours": len(points),
            "data": points,
        }
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not load trend data: {exc}") from exc

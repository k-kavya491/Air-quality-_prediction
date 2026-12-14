"""
AQI Forecast API endpoint.

Attempt order
─────────────
1. Live data  — query InfluxDB for the most recent valid 24-hour
               window, run the trained models, return data_source="live".
2. Historical — fall back to the pre-processed city CSV when live
               data is insufficient, return data_source="historical_dataset".

Both paths run the same LSTM + GRU inference and persistence baseline.
Results include health impact classifications and 90% prediction intervals.
"""

from pathlib import Path
from threading import Lock
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import tensorflow as tf
from fastapi import APIRouter, HTTPException

from services.forecast_service import (
    MODEL_FEATURES,
    LOOKBACK_HOURS,
    get_live_forecast_window,
)
from services.health_advice import classify_forecast
from services.prediction_uncertainty import add_uncertainty


BASE = Path(__file__).resolve().parent.parent
DATA_DIR = BASE / "data" / "processed"
MODEL_DIR = BASE / "models"
SCALER_PATH = BASE / "data" / "ml_ready" / "feature_scaler.npz"
TARGET_SCALER_PATH = BASE / "data" / "ml_ready" / "target_scaler.npz"

router = APIRouter(prefix="/forecast", tags=["AQI Forecasting"])

SUPPORTED_CITIES = {
    "visakhapatnam",
    "hyderabad",
    "delhi",
    "mumbai",
    "chennai",
    "bengaluru",
    "kolkata",
}

_models: dict = {}
_model_lock = Lock()


def _load_model(name: str):
    with _model_lock:
        if name not in _models:
            _models[name] = tf.keras.models.load_model(
                MODEL_DIR / f"{name}_model.keras",
                compile=False,
            )
        return _models[name]


def _run_inference(values: np.ndarray, features: list, horizons: list,
                   mean: np.ndarray, std: np.ndarray) -> dict:
    """
    Normalise ``values`` (shape 24×N), run LSTM + GRU, build persistence.
    Returns dict with keys lstm, gru, persistence (each a list of floats).

    Note: the production LSTM and GRU models were trained on un-scaled targets,
    so their outputs are already in real AQI units (no inverse transform needed).
    """
    normalized = (values - mean) / std
    X = normalized.reshape(1, LOOKBACK_HOURS, len(features))

    aqi_index = features.index("aqi_extended_estimate")
    last_aqi = float(values[-1, aqi_index])

    predictions: dict = {}
    for name in ("lstm", "gru"):
        model = _load_model(name)
        output = model.predict(X, verbose=0)[0]

        if len(output) != len(horizons):
            raise ValueError(f"{name.upper()} returned unexpected output shape")
        if not np.isfinite(output).all():
            raise ValueError(f"{name.upper()} returned invalid predictions")

        # Clamp to physically valid AQI range
        output = np.clip(output, 0.0, 500.0)
        predictions[name] = [round(float(v), 2) for v in output]

    predictions["persistence"] = [round(last_aqi, 2) for _ in horizons]
    return predictions


def _find_latest_valid_csv_window(df: pd.DataFrame, features: list) -> pd.DataFrame | None:
    """
    Search backward through the historical CSV for the most recent valid
    24-hour window (consecutive hours, finite values, AQI quality flags).
    """
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="raise")
    df = df.sort_values("timestamp").reset_index(drop=True)

    if len(df) < LOOKBACK_HOURS:
        return None

    for end in range(len(df), LOOKBACK_HOURS - 1, -1):
        window = df.iloc[end - LOOKBACK_HOURS:end]

        gaps = window["timestamp"].diff().dropna()
        if not gaps.eq(pd.Timedelta(hours=1)).all():
            continue

        values = window[features].to_numpy(dtype=np.float32)
        if not np.isfinite(values).all():
            continue

        if "aqi_training_eligible" in window.columns:
            if not (
                window["aqi_training_eligible"]
                .astype(str).str.lower().eq("true").all()
            ):
                continue

        if "aqi_long_gap_flag" in window.columns:
            if (
                window["aqi_long_gap_flag"]
                .astype(str).str.lower().eq("true").any()
            ):
                continue

        return window

    return None


@router.get("/{city}")
def forecast_city(city: str):
    city = city.lower()

    if city not in SUPPORTED_CITIES:
        raise HTTPException(status_code=404, detail="City not supported")

    # Load scaler (shared by both paths)
    try:
        scaler = np.load(SCALER_PATH)
        features: list = scaler["features"].tolist()
        horizons: list = scaler["horizons"].tolist()
        mean: np.ndarray = scaler["mean"]
        std: np.ndarray = scaler["std"]
    except (OSError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail="Forecast unavailable: scaler file missing or corrupt",
        ) from exc

    # Validate that the scaler's feature list matches what we expect
    if features != MODEL_FEATURES:
        raise HTTPException(
            status_code=503,
            detail="Forecast unavailable: scaler feature mismatch",
        )

    # ── Path 1: live InfluxDB data ────────────────────────────────────
    live = get_live_forecast_window(city)

    if live is not None:
        window = live["window"]
        last_observation = live["last_observation"]

        try:
            values = window[features].to_numpy(dtype=np.float32)
            predictions = _run_inference(values, features, horizons, mean, std)
        except (ValueError, tf.errors.OpError) as exc:
            # Live inference failed — fall through to historical
            live = None
        else:
            forecasts = [
                {
                    "horizon_hours": int(h),
                    "forecast_timestamp": (
                        datetime.now(timezone.utc) + timedelta(hours=int(h))
                    ).isoformat(),
                    "lstm": predictions["lstm"][i],
                    "gru": predictions["gru"][i],
                    "persistence": predictions["persistence"][i],
                }
                for i, h in enumerate(horizons)
            ]
            last_aqi = float(values[-1, features.index("aqi_extended_estimate")])
            forecasts = classify_forecast(forecasts)
            forecasts = add_uncertainty(forecasts)

            return {
                "city": city,
                "status": "experimental",
                "data_source": "live",
                "last_observation": last_observation.isoformat(),
                "latest_dataset_observation": None,
                "using_older_window": False,
                "latest_estimated_aqi": round(last_aqi, 2),
                "forecasts": forecasts,
                "warning": (
                    "These are experimental forecasts generated from live "
                    "InfluxDB readings. Do not use for health decisions."
                ),
            }

    # ── Path 2: historical CSV fallback ──────────────────────────────
    csv_path = DATA_DIR / f"{city}_model_dataset.csv"
    if not csv_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Historical city dataset not found",
        )

    try:
        df = pd.read_csv(csv_path)
        missing = [f for f in features if f not in df.columns]
        if missing:
            raise ValueError(f"Missing features in CSV: {missing}")

        window = _find_latest_valid_csv_window(df, features)
        if window is None:
            raise HTTPException(
                status_code=503,
                detail="No valid 24-hour historical window available",
            )

        values = window[features].to_numpy(dtype=np.float32)
        predictions = _run_inference(values, features, horizons, mean, std)

        last_observation = pd.to_datetime(
            window["timestamp"], utc=True
        ).iloc[-1]
        latest_dataset_observation = pd.to_datetime(
            df["timestamp"], utc=True
        ).max()

        forecasts = [
            {
                "horizon_hours": int(h),
                "forecast_timestamp": (
                    datetime.now(timezone.utc) + timedelta(hours=int(h))
                ).isoformat(),
                "lstm": predictions["lstm"][i],
                "gru": predictions["gru"][i],
                "persistence": predictions["persistence"][i],
            }
            for i, h in enumerate(horizons)
        ]
        last_aqi = float(values[-1, features.index("aqi_extended_estimate")])
        forecasts = classify_forecast(forecasts)
        forecasts = add_uncertainty(forecasts)

        return {
            "city": city,
            "status": "experimental",
            "data_source": "historical_dataset",
            "last_observation": last_observation.isoformat(),
            "latest_dataset_observation": latest_dataset_observation.isoformat(),
            "using_older_window": bool(
                last_observation < latest_dataset_observation
            ),
            "latest_estimated_aqi": round(last_aqi, 2),
            "forecasts": forecasts,
            "warning": (
                "Live data was insufficient. These are experimental forecasts "
                "from the historical processed dataset. "
                "Do not use for health decisions."
            ),
        }

    except HTTPException:
        raise
    except (ValueError, KeyError, OSError, tf.errors.OpError) as exc:
        raise HTTPException(
            status_code=503,
            detail="Forecast unavailable: invalid or missing model data",
        ) from exc

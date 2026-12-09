
from pathlib import Path
import argparse

import numpy as np
import pandas as pd
import tensorflow as tf


BASE = Path(__file__).resolve().parent
SCALER_PATH = BASE / "data" / "ml_ready" / "feature_scaler.npz"
MODEL_DIR = BASE / "models"

LOOKBACK = 24


def predict(csv_path):
    # Load saved feature scaler
    scaler = np.load(SCALER_PATH)

    features = scaler["features"].tolist()
    horizons = scaler["horizons"].tolist()
    mean = scaler["mean"]
    std = scaler["std"]

    # Load historical environmental dataset
    df = pd.read_csv(csv_path)

    missing = [
        column for column in features
        if column not in df.columns
    ]

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    if len(df) < LOOKBACK:
        raise ValueError(
            "At least 24 hourly observations are required"
        )

    # Validate hourly timestamps
    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(
            df["timestamp"],
            utc=True,
            errors="raise",
        )

        df = df.sort_values("timestamp")

        recent_times = df["timestamp"].tail(LOOKBACK)
        gaps = recent_times.diff().dropna()

        if not (gaps == pd.Timedelta(hours=1)).all():
            raise ValueError(
                "Latest 24 records must be consecutive hourly readings"
            )
    else:
        print(
            "Warning: Timestamp column missing; "
            "hourly spacing cannot be verified."
        )

    # Validate AQI quality when flags are available
    recent_df = df.tail(LOOKBACK)

    if "aqi_training_eligible" in recent_df.columns:
        eligible = (
            recent_df["aqi_training_eligible"]
            .astype(str)
            .str.lower()
            .eq("true")
        )

        if not eligible.all():
            raise ValueError(
                "Latest 24 records contain ineligible AQI estimates"
            )

    if "aqi_long_gap_flag" in recent_df.columns:
        long_gap = (
            recent_df["aqi_long_gap_flag"]
            .astype(str)
            .str.lower()
            .eq("true")
        )

        if long_gap.any():
            raise ValueError(
                "Latest 24 records contain long-gap AQI estimates"
            )

    # Extract six input features
    recent = recent_df[features].to_numpy(
        dtype=np.float32
    )

    if not np.isfinite(recent).all():
        raise ValueError(
            "Recent observations contain missing or invalid values"
        )

    # Apply training-time normalization
    normalized = (recent - mean) / std

    X = normalized.reshape(
        1,
        LOOKBACK,
        len(features),
    )

    # Latest AQI for persistence baseline
    aqi_index = features.index(
        "aqi_extended_estimate"
    )

    last_aqi = float(recent[-1, aqi_index])

    results = {
        "horizon_hours": horizons
    }

    # Generate LSTM and GRU forecasts
    for name in ["lstm", "gru"]:
        model_path = MODEL_DIR / f"{name}_model.keras"

        if not model_path.exists():
            raise FileNotFoundError(
                f"Model not found: {model_path}"
            )

        model = tf.keras.models.load_model(model_path)

        forecast = model.predict(
            X,
            verbose=0,
        )[0]

        if len(forecast) != len(horizons):
            raise ValueError(
                f"{name.upper()} returned an unexpected output shape"
            )

        if not np.isfinite(forecast).all():
            raise ValueError(
                f"{name.upper()} returned invalid predictions"
            )

        results[name.upper()] = [
            round(float(value), 2)
            for value in forecast
        ]

    # Persistence baseline
    results["Persistence"] = [
        round(last_aqi, 2)
        for _ in horizons
    ]

    # Create forecast table
    output = pd.DataFrame(results)

    print("\n=== AIRSENSE AQI FORECAST ===")
    print(output.to_string(index=False))

    # Save predictions to CSV
    forecast_dir = BASE / "data" / "evaluation"
    forecast_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    forecast_path = (
        forecast_dir / "visakhapatnam_forecast.csv"
    )

    output.to_csv(
        forecast_path,
        index=False,
    )

    print("\nForecast saved to:", forecast_path)

    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate AirSense AQI forecasts"
    )

    parser.add_argument(
        "csv_path",
        help="CSV file containing at least 24 hourly observations",
    )

    args = parser.parse_args()

    predict(args.csv_path)

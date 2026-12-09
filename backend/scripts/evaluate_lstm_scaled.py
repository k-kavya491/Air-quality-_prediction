
from pathlib import Path

import numpy as np
import pandas as pd
import tensorflow as tf

BASE = Path(__file__).resolve().parent
DATA = BASE / "data" / "ml_ready"
MODELS = BASE / "models"
EXPERIMENTS = MODELS / "experiments"
OUTPUT = BASE / "data" / "evaluation"

OUTPUT.mkdir(parents=True, exist_ok=True)

HORIZONS = [1, 3, 6, 24]


def calculate_metrics(actual, predicted):
    mae = np.mean(np.abs(actual - predicted), axis=0)
    rmse = np.sqrt(
        np.mean((actual - predicted) ** 2, axis=0)
    )
    return mae, rmse


def main():
    X_test = np.load(DATA / "X_test.npy")
    y_test = np.load(DATA / "y_test.npy")

    scaler = np.load(
        EXPERIMENTS / "lstm_target_scaler.npz"
    )

    target_mean = scaler["mean"]
    target_std = scaler["std"]

    model_paths = {
        "Original LSTM": MODELS / "lstm_model.keras",
        "GRU": MODELS / "gru_model.keras",
        "Scaled LSTM": (
            EXPERIMENTS / "lstm_scaled_model.keras"
        ),
    }

    predictions = {}

    for name, path in model_paths.items():
        model = tf.keras.models.load_model(
            path,
            compile=False,
        )

        output = model.predict(
            X_test,
            verbose=0,
        )

        if name == "Scaled LSTM":
            output = output * target_std + target_mean

        predictions[name] = output

    # The first feature is standardized AQI.
    # Convert it back to original AQI units.
    input_scaler = np.load(
        DATA / "feature_scaler.npz"
    )

    feature_names = input_scaler["features"].tolist()
    aqi_index = feature_names.index(
        "aqi_extended_estimate"
    )

    latest_aqi = (
        X_test[:, -1, aqi_index]
        * input_scaler["std"][aqi_index]
        + input_scaler["mean"][aqi_index]
    )

    predictions["Persistence"] = np.repeat(
        latest_aqi[:, None],
        len(HORIZONS),
        axis=1,
    )

    rows = []

    for name, output in predictions.items():
        mae, rmse = calculate_metrics(
            y_test,
            output,
        )

        for index, horizon in enumerate(HORIZONS):
            rows.append({
                "model": name,
                "horizon_hours": horizon,
                "mae": round(float(mae[index]), 3),
                "rmse": round(float(rmse[index]), 3),
            })

    results = pd.DataFrame(rows)

    print("\nMODEL COMPARISON")
    print(results.to_string(index=False))

    output_path = (
        OUTPUT / "scaled_lstm_comparison.csv"
    )

    results.to_csv(output_path, index=False)

    print("\nResults saved to:", output_path)


if __name__ == "__main__":
    main()


from pathlib import Path
import json

import numpy as np
import pandas as pd
import tensorflow as tf

BASE = Path(__file__).resolve().parent
DATA = BASE / "data" / "ml_ready"
MODELS = BASE / "models"
OUTPUT = BASE / "data" / "evaluation"

OUTPUT.mkdir(parents=True, exist_ok=True)

HORIZONS = [1, 3, 6, 24]


def metrics(actual, predicted):
    errors = actual - predicted

    return {
        "MAE": float(np.mean(np.abs(errors))),
        "RMSE": float(np.sqrt(np.mean(errors ** 2))),
    }


def evaluate(name, predictions, actual):
    results = []

    for index, horizon in enumerate(HORIZONS):
        scores = metrics(
            actual[:, index],
            predictions[:, index],
        )

        results.append({
            "model": name,
            "horizon_hours": horizon,
            **scores,
        })

    return results


def main():
    X_test = np.load(DATA / "X_test.npy")
    y_test = np.load(DATA / "y_test.npy")

    scaler = np.load(DATA / "feature_scaler.npz")
    feature_names = scaler["features"].tolist()

    if scaler["horizons"].tolist() != HORIZONS:
        raise ValueError("Forecast horizons do not match the dataset")

    if X_test.shape[1:] != (24, 6):
        raise ValueError("Unexpected test input shape")

    if y_test.ndim != 2 or y_test.shape[1] != len(HORIZONS):
        raise ValueError("Unexpected test target shape")

    if not np.isfinite(X_test).all() or not np.isfinite(y_test).all():
        raise ValueError("Test data contains invalid values")

    print("TEST:", X_test.shape, y_test.shape)

    all_results = []
    predictions_table = pd.DataFrame({
        f"actual_{h}h": y_test[:, i]
        for i, h in enumerate(HORIZONS)
    })

    for name in ["lstm", "gru"]:
        model = tf.keras.models.load_model(
            MODELS / f"{name}_model.keras"
        )

        predictions = model.predict(
            X_test,
            verbose=0,
        )

        if predictions.shape != y_test.shape:
            raise ValueError(f"{name}: unexpected prediction shape")

        if not np.isfinite(predictions).all():
            raise ValueError(f"{name}: non-finite predictions")

        all_results.extend(
            evaluate(name.upper(), predictions, y_test)
        )

        for i, horizon in enumerate(HORIZONS):
            predictions_table[f"{name}_{horizon}h"] = (
                predictions[:, i]
            )

    # Persistence baseline:
    # future AQI = most recent AQI in the input window.
    aqi_index = feature_names.index(
        "aqi_extended_estimate"
    )

    mean = scaler["mean"]
    std = scaler["std"]

    last_aqi = (
        X_test[:, -1, aqi_index] * std[aqi_index]
        + mean[aqi_index]
    )

    baseline = np.repeat(
        last_aqi[:, None],
        len(HORIZONS),
        axis=1,
    )

    all_results.extend(
        evaluate("Persistence", baseline, y_test)
    )

    for i, horizon in enumerate(HORIZONS):
        predictions_table[f"baseline_{horizon}h"] = (
            baseline[:, i]
        )

    results_df = pd.DataFrame(all_results)

    results_df.to_csv(
        OUTPUT / "model_metrics.csv",
        index=False,
    )

    predictions_table.to_csv(
        OUTPUT / "actual_vs_predicted.csv",
        index=False,
    )

    print("\n=== TEST RESULTS ===")
    print(
        results_df.round(3).to_string(index=False)
    )

    print("\nResults saved to:", OUTPUT)


if __name__ == "__main__":
    main()

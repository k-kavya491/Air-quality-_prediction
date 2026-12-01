
from pathlib import Path
import csv
import numpy as np
import tensorflow as tf

BASE = Path(__file__).resolve().parent
DATA_DIR = BASE / "data" / "ml_ready_pollutants"
MODEL_DIR = BASE / "models" / "experiments" / "pollutants"
OUT_DIR = BASE / "data" / "evaluation"
OUT_DIR.mkdir(parents=True, exist_ok=True)

X_test = np.load(DATA_DIR / "X_test.npy")
y_test = np.load(DATA_DIR / "y_test.npy")

feature_scaler = np.load(
    DATA_DIR / "feature_scaler.npz"
)
target_scaler = np.load(
    MODEL_DIR / "target_scaler.npz"
)

target_mean = target_scaler["mean"]
target_std = target_scaler["std"]

horizons = [1, 3, 6, 24]

# AQI is the first input feature.
# Undo input normalization to obtain its last value.
aqi_mean = feature_scaler["mean"][0]
aqi_std = feature_scaler["std"][0]

last_aqi = (
    X_test[:, -1, 0] * aqi_std + aqi_mean
)

persistence = np.repeat(
    last_aqi[:, None], len(horizons), axis=1
)

def calculate_metrics(actual, predicted):
    mae = np.mean(
        np.abs(actual - predicted), axis=0
    )
    rmse = np.sqrt(
        np.mean(
            (actual - predicted) ** 2, axis=0
        )
    )
    return mae, rmse


predictions = {
    "Persistence": persistence
}

for kind in ["lstm", "gru"]:
    path = MODEL_DIR / f"{kind}_model.keras"

    model = tf.keras.models.load_model(
        path, compile=False
    )

    scaled_predictions = model.predict(
        X_test, verbose=0
    )

    predictions[
        f"Enhanced {kind.upper()}"
    ] = (
        scaled_predictions * target_std
        + target_mean
    )

rows = []

print("\nTEST RESULTS (AQI UNITS)")
print("-" * 65)

for name, predicted in predictions.items():
    mae, rmse = calculate_metrics(
        y_test, predicted
    )

    print(f"\n{name}")

    for i, horizon in enumerate(horizons):
        print(
            f"{horizon:>2}h | "
            f"MAE: {mae[i]:8.3f} | "
            f"RMSE: {rmse[i]:8.3f}"
        )

        rows.append({
            "model": name,
            "horizon_hours": horizon,
            "mae": round(float(mae[i]), 3),
            "rmse": round(float(rmse[i]), 3),
            "test_samples": len(y_test),
        })

output = OUT_DIR / "pollutant_model_metrics.csv"

with output.open(
    "w", newline="", encoding="utf-8"
) as file:
    writer = csv.DictWriter(
        file,
        fieldnames=list(rows[0].keys())
    )
    writer.writeheader()
    writer.writerows(rows)

print("\nSaved:", output)

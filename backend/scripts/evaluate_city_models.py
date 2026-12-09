
from pathlib import Path

import numpy as np
import pandas as pd
import tensorflow as tf

from prepare_training_sequences import (
    CITIES,
    build_city_sequences,
    split_city,
)

BASE = Path(__file__).resolve().parent
DATA = BASE / "data" / "ml_ready"
MODELS = BASE / "models"
EXPERIMENTS = MODELS / "experiments"
OUTPUT = BASE / "data" / "evaluation"
OUTPUT.mkdir(parents=True, exist_ok=True)

X_test = np.load(DATA / "X_test.npy")
y_test = np.load(DATA / "y_test.npy")

city_labels = []
reconstructed_y = []

for city in CITIES:
    data = build_city_sequences(city)

    if data is None:
        continue

    _, targets = split_city(data)["test"]

    if len(targets):
        city_labels.extend([city] * len(targets))
        reconstructed_y.append(targets)

if not reconstructed_y:
    raise RuntimeError("No test sequences found")

combined_y = np.concatenate(reconstructed_y, axis=0)

if not np.array_equal(combined_y, y_test):
    raise RuntimeError(
        "Saved test targets do not match reconstructed targets"
    )

city_labels = np.array(city_labels)

scaler = np.load(DATA / "feature_scaler.npz")
features = scaler["features"].tolist()
horizons = scaler["horizons"].tolist()

aqi_index = features.index("aqi_extended_estimate")

latest_aqi = (
    X_test[:, -1, aqi_index] * scaler["std"][aqi_index]
    + scaler["mean"][aqi_index]
)

predictions = {
    "Persistence": np.repeat(
        latest_aqi[:, None],
        len(horizons),
        axis=1,
    )
}

model_paths = {
    "Original LSTM": MODELS / "lstm_model.keras",
    "GRU": MODELS / "gru_model.keras",
    "Scaled LSTM": EXPERIMENTS / "lstm_scaled_model.keras",
}

target_scaler = np.load(
    EXPERIMENTS / "lstm_target_scaler.npz"
)

for name, path in model_paths.items():
    model = tf.keras.models.load_model(
        path,
        compile=False,
    )

    output = model.predict(X_test, verbose=0)

    if name == "Scaled LSTM":
        output = (
            output * target_scaler["std"]
            + target_scaler["mean"]
        )

    predictions[name] = output

rows = []

for city in CITIES:
    mask = city_labels == city
    count = int(mask.sum())

    if count == 0:
        print(f"{city}: no test sequences")
        continue

    actual = y_test[mask]

    for name, predicted in predictions.items():
        city_predicted = predicted[mask]

        mae = np.mean(
            np.abs(actual - city_predicted),
            axis=0,
        )

        rmse = np.sqrt(
            np.mean(
                (actual - city_predicted) ** 2,
                axis=0,
            )
        )

        for index, horizon in enumerate(horizons):
            rows.append({
                "city": city,
                "model": name,
                "horizon_hours": int(horizon),
                "test_sequences": count,
                "mae": round(float(mae[index]), 3),
                "rmse": round(float(rmse[index]), 3),
            })

results = pd.DataFrame(rows)

print("\nCITY-WISE MODEL EVALUATION")
print(results.to_string(index=False))

path = OUTPUT / "city_model_metrics.csv"
results.to_csv(path, index=False)

print("\nSaved:", path)

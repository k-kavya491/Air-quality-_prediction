
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
DATA_DIR = BASE / "data" / "processed"
OUT_DIR = BASE / "data" / "ml_ready"

CITIES = [
    "visakhapatnam",
    "hyderabad",
    "delhi",
    "mumbai",
    "chennai",
    "bengaluru",
    "kolkata",
]

FEATURES = [
    "aqi_extended_estimate",
    "temperature_c",
    "humidity_percent",
    "pressure_hpa",
    "wind_speed_kmh",
    "precipitation_mm",
]

TARGET = "aqi_extended_estimate"
LOOKBACK = 24
HORIZONS = [1, 3, 6, 24]
GAP = LOOKBACK + max(HORIZONS)


def build_city_sequences(city):
    path = DATA_DIR / f"{city}_model_dataset.csv"

    df = pd.read_csv(path)

    df["timestamp"] = pd.to_datetime(
        df["timestamp"], utc=True
    )

    df = df.sort_values("timestamp")

    if df["timestamp"].duplicated().any():
        raise ValueError(f"Duplicate timestamps: {city}")

    df = df.set_index("timestamp").asfreq("1h")

    for col in FEATURES:
        df[col] = pd.to_numeric(
            df[col], errors="coerce"
        )

    values = df[FEATURES].to_numpy(dtype=np.float32)
    targets = df[TARGET].to_numpy(dtype=np.float32)

    X, y, times = [], [], []

    for end in range(LOOKBACK - 1, len(df) - max(HORIZONS)):
        start = end - LOOKBACK + 1

        x_window = values[start:end + 1]

        future = [
            targets[end + horizon]
            for horizon in HORIZONS
        ]

        if not np.isfinite(x_window).all():
            continue

        if not np.isfinite(future).all():
            continue

        X.append(x_window)
        y.append(future)
        times.append(end)

    if not X:
        return None

    return (
        np.asarray(X, dtype=np.float32),
        np.asarray(y, dtype=np.float32),
        np.asarray(times, dtype=np.int64),
        df.index,
    )


def split_city(data):
    X, y, ends, index = data

    n_hours = len(index)

    train_cut = int(n_hours * 0.70)
    val_cut = int(n_hours * 0.85)

    # Each sample's last target is 24 hours
    # after the input window ends.
    #
    # Assign complete sample intervals to one split.
    # Samples crossing boundaries are excluded.

    train_mask = ends + max(HORIZONS) < train_cut

    val_mask = (
        (ends - LOOKBACK + 1 >= train_cut + GAP)
        & (ends + max(HORIZONS) < val_cut)
    )

    test_mask = (
        (ends - LOOKBACK + 1 >= val_cut + GAP)
        & (ends + max(HORIZONS) < n_hours)
    )

    return {
        "train": (X[train_mask], y[train_mask]),
        "val": (X[val_mask], y[val_mask]),
        "test": (X[test_mask], y[test_mask]),
    }


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    combined = {
        "train": [],
        "val": [],
        "test": [],
    }

    for city in CITIES:
        data = build_city_sequences(city)

        if data is None:
            print(f"{city}: no valid sequences")
            continue

        splits = split_city(data)

        print(f"\n{city.upper()}")

        for name, (X, y) in splits.items():
            print(f"{name}: {len(X)} sequences")

            if len(X):
                combined[name].append((X, y))

    arrays = {}

    for name, parts in combined.items():
        if not parts:
            print(f"No {name} sequences available")
            return

        arrays[name] = (
            np.concatenate(
                [part[0] for part in parts], axis=0
            ),
            np.concatenate(
                [part[1] for part in parts], axis=0
            ),
        )

    X_train, y_train = arrays["train"]

    # Fit feature normalization on training inputs only.
    flat = X_train.reshape(-1, len(FEATURES))

    mean = flat.mean(axis=0)
    std = flat.std(axis=0)
    std[std < 1e-8] = 1.0

    # AQI targets remain on their original scale.
    for name, (X, y) in arrays.items():
        X_scaled = (X - mean) / std

        np.save(
            OUT_DIR / f"X_{name}.npy",
            X_scaled.astype(np.float32),
        )

        np.save(
            OUT_DIR / f"y_{name}.npy",
            y.astype(np.float32),
        )

        print(
            f"{name.upper()}: "
            f"X={X_scaled.shape}, y={y.shape}"
        )

    np.savez(
        OUT_DIR / "feature_scaler.npz",
        mean=mean,
        std=std,
        features=np.array(FEATURES),
        horizons=np.array(HORIZONS),
    )

    print("\nTraining dataset saved:", OUT_DIR)


if __name__ == "__main__":
    main()

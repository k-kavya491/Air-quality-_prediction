
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
DATA_DIR = BASE / "data" / "processed"
OUT_DIR = BASE / "data" / "ml_ready_pollutants"

CITIES = [
    "visakhapatnam", "hyderabad", "delhi",
    "mumbai", "chennai", "bengaluru", "kolkata",
]

FEATURES = [
    "aqi_extended_estimate",
    "temperature_c",
    "humidity_percent",
    "pressure_hpa",
    "wind_speed_kmh",
    "precipitation_mm",
    "pm25", "pm10", "no2", "o3",
]

POLLUTANTS = ["pm25", "pm10", "no2", "o3"]
INDICATORS = [f"{p}_missing" for p in POLLUTANTS]
ALL_FEATURES = FEATURES + INDICATORS

TARGET = "aqi_extended_estimate"
LOOKBACK = 24
HORIZONS = [1, 3, 6, 24]
GAP = LOOKBACK + max(HORIZONS)


def load_city(city):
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

    # Record missingness before filling.
    for col in POLLUTANTS:
        df[f"{col}_missing"] = (
            df[col].isna().astype(np.float32)
        )

    return df


def split_bounds(df):
    n = len(df)
    return int(n * 0.70), int(n * 0.85)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    city_frames = {
        city: load_city(city) for city in CITIES
    }

    # Fit fallback values using training periods only.
    training_values = []

    for df in city_frames.values():
        train_cut, _ = split_bounds(df)
        training_values.append(
            df.iloc[:train_cut][POLLUTANTS]
        )

    training_values = pd.concat(training_values)
    fallback = training_values.median()

    if fallback.isna().any():
        raise ValueError(
            "A pollutant has no training observations"
        )

    combined = {
        "train": [], "val": [], "test": []
    }

    for city, df in city_frames.items():
        train_cut, val_cut = split_bounds(df)
        n_hours = len(df)

        # Only past observations may fill later hours.
        df[POLLUTANTS] = (
            df[POLLUTANTS]
            .ffill()
            .fillna(fallback)
        )

        values = df[ALL_FEATURES].to_numpy(
            dtype=np.float32
        )
        targets = df[TARGET].to_numpy(
            dtype=np.float32
        )

        counts = {
            "train": 0, "val": 0, "test": 0
        }

        for end in range(
            LOOKBACK - 1,
            n_hours - max(HORIZONS)
        ):
            start = end - LOOKBACK + 1

            x = values[start:end + 1]
            y = np.array(
                [targets[end + h] for h in HORIZONS],
                dtype=np.float32
            )

            if not np.isfinite(x).all():
                continue
            if not np.isfinite(y).all():
                continue

            if end + max(HORIZONS) < train_cut:
                split = "train"
            elif (
                start >= train_cut + GAP
                and end + max(HORIZONS) < val_cut
            ):
                split = "val"
            elif (
                start >= val_cut + GAP
                and end + max(HORIZONS) < n_hours
            ):
                split = "test"
            else:
                continue

            combined[split].append((x, y))
            counts[split] += 1

        print(city, counts)

    arrays = {}

    for split, samples in combined.items():
        if not samples:
            raise ValueError(
                f"No {split} sequences available"
            )

        X = np.stack([s[0] for s in samples])
        y = np.stack([s[1] for s in samples])
        arrays[split] = (X, y)

    # Normalize only the 10 measurements.
    # Keep missing indicators as 0 or 1.
    X_train = arrays["train"][0]
    flat = X_train[:, :, :len(FEATURES)].reshape(
        -1, len(FEATURES)
    )

    mean = flat.mean(axis=0)
    std = flat.std(axis=0)
    std[std < 1e-8] = 1.0

    for split, (X, y) in arrays.items():
        X = X.copy()

        X[:, :, :len(FEATURES)] = (
            X[:, :, :len(FEATURES)] - mean
        ) / std

        np.save(
            OUT_DIR / f"X_{split}.npy",
            X.astype(np.float32)
        )
        np.save(
            OUT_DIR / f"y_{split}.npy",
            y.astype(np.float32)
        )

        print(
            f"{split.upper()}: "
            f"X={X.shape}, y={y.shape}"
        )

    np.savez(
        OUT_DIR / "feature_scaler.npz",
        mean=mean,
        std=std,
        features=np.array(ALL_FEATURES),
        horizons=np.array(HORIZONS),
        pollutant_fallback=fallback.to_numpy(),
    )

    print("\nSaved to:", OUT_DIR)


if __name__ == "__main__":
    main()

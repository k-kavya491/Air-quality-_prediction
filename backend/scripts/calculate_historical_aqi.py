
from pathlib import Path
import numpy as np
import pandas as pd

DATA_DIR = Path("data/historical")

CITIES = [
    "visakhapatnam",
    "hyderabad",
    "delhi",
    "mumbai",
    "chennai",
    "bengaluru",
    "kolkata",
]

# CPCB PM concentration breakpoints.
# Concentrations are in micrograms per cubic metre.
# Each pair is (concentration, AQI sub-index).
BREAKPOINTS = {
    "pm25": [
        (0, 0), (30, 50), (60, 100),
        (90, 200), (120, 300),
        (250, 400), (500, 500),
    ],
    "pm10": [
        (0, 0), (50, 50), (100, 100),
        (250, 200), (350, 300),
        (430, 400), (600, 500),
    ],
}


def calculate_subindex(value, pollutant):
    if pd.isna(value) or value < 0:
        return np.nan

    points = BREAKPOINTS[pollutant]

    # Values beyond the last endpoint are capped
    # for this provisional 0-500 AQI estimate.
    if value >= points[-1][0]:
        return 500.0

    for i in range(1, len(points)):
        c_low, aqi_low = points[i - 1]
        c_high, aqi_high = points[i]

        if value <= c_high:
            return (
                (aqi_high - aqi_low)
                * (value - c_low)
                / (c_high - c_low)
                + aqi_low
            )

    return np.nan


for city in CITIES:
    path = DATA_DIR / f"{city}_hourly_pollutants.csv"

    df = pd.read_csv(path)

    df["timestamp"] = pd.to_datetime(
        df["timestamp"], utc=True
    )

    df = (
        df.set_index("timestamp")
        .sort_index()
        .asfreq("1h")
    )

    # Use observed hourly values, not interpolated ones.
    # Require at least 16 valid hours in each 24-hour window.
    for pollutant in ["pm25", "pm10"]:
        rolling_mean = df[pollutant].rolling(
            window=24,
            min_periods=16
        ).mean()

        df[f"{pollutant}_24h_avg"] = rolling_mean

        df[f"{pollutant}_subindex"] = (
            rolling_mean.apply(
                lambda value: calculate_subindex(
                    value, pollutant
                )
            )
        )

    # Provisional particulate-matter AQI estimate.
    df["aqi_pm_estimate"] = df[
        ["pm25_subindex", "pm10_subindex"]
    ].max(axis=1)

    # Record how many PM sub-indices are available.
    df["pm_subindex_count"] = df[
        ["pm25_subindex", "pm10_subindex"]
    ].notna().sum(axis=1)

    output = (
        DATA_DIR / f"{city}_hourly_pm_aqi_estimate.csv"
    )

    df.to_csv(output)

    print(f"\n========== {city.upper()} ==========")
    print("Total hourly rows:", len(df))
    print(
        "Rows with PM AQI estimate:",
        df["aqi_pm_estimate"].notna().sum()
    )
    print(
        "Rows with both PM sub-indices:",
        (df["pm_subindex_count"] == 2).sum()
    )
    print("Saved:", output)

print("\n=== PM AQI ESTIMATION COMPLETE ===")

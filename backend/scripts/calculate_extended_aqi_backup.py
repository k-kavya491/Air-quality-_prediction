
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

# CPCB AQI breakpoints: concentration ranges and AQI ranges.
# NO2 and O3 concentrations are in µg/m³.
BREAKPOINTS = {
    "pm25": [
        (0, 30, 0, 50),
        (31, 60, 51, 100),
        (61, 90, 101, 200),
        (91, 120, 201, 300),
        (121, 250, 301, 400),
        (251, 500, 401, 500),
    ],
    "pm10": [
        (0, 50, 0, 50),
        (51, 100, 51, 100),
        (101, 250, 101, 200),
        (251, 350, 201, 300),
        (351, 430, 301, 400),
        (431, 600, 401, 500),
    ],
    "no2": [
        (0, 40, 0, 50),
        (41, 80, 51, 100),
        (81, 180, 101, 200),
        (181, 280, 201, 300),
        (281, 400, 301, 400),
        (401, 1000, 401, 500),
    ],
    "o3": [
        (0, 50, 0, 50),
        (51, 100, 51, 100),
        (101, 168, 101, 200),
        (169, 208, 201, 300),
        (209, 748, 301, 400),
        (749, 1000, 401, 500),
    ],
}



def calculate_subindex(value, pollutant):
    if pd.isna(value) or not np.isfinite(value) or value < 0:
        return np.nan

    breakpoints = BREAKPOINTS[pollutant]

    # Use continuous concentration boundaries so decimal
    # concentrations do not fall into gaps.
    for i, (c_low, c_high, i_low, i_high) in enumerate(breakpoints):
        if i == 0:
            lower = c_low
        else:
            lower = breakpoints[i - 1][1]

        if lower <= value <= c_high:
            return float(
                np.clip(
                    i_low
                    + (value - lower)
                    * (i_high - i_low)
                    / (c_high - lower),
                    0,
                    500,
                )
            )

    if value > breakpoints[-1][1]:
        return 500.0

    return np.nan

    if pd.isna(value) or value < 0:
        return np.nan

    for c_low, c_high, i_low, i_high in BREAKPOINTS[pollutant]:
        if c_low <= value <= c_high:
            return (
                (i_high - i_low)
                * (value - c_low)
                / (c_high - c_low)
                + i_low
            )

    if value > BREAKPOINTS[pollutant][-1][1]:
        return 500.0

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

    # NO2 conversion from ppb to µg/m³.
    # Approximate conversion at 25°C and 1 atm.
    df["no2_ugm3"] = df["no2"] * (46.0055 / 24.45)

    # Use 24-hour PM and NO2 averages.
    for pollutant in ["pm25", "pm10", "no2_ugm3"]:
        df[f"{pollutant}_avg"] = df[pollutant].rolling(
            window=24,
            min_periods=18
        ).mean()

    # Use 8-hour O3 average.
    df["o3_avg"] = df["o3"].rolling(
        window=8,
        min_periods=6
    ).mean()

    # Calculate sub-indices.
    df["pm25_subindex"] = df["pm25_avg"].apply(
        lambda x: calculate_subindex(x, "pm25")
    )
    df["pm10_subindex"] = df["pm10_avg"].apply(
        lambda x: calculate_subindex(x, "pm10")
    )
    df["no2_subindex"] = df["no2_ugm3_avg"].apply(
        lambda x: calculate_subindex(x, "no2")
    )
    df["o3_subindex"] = df["o3_avg"].apply(
        lambda x: calculate_subindex(x, "o3")
    )

    columns = [
        "pm25_subindex",
        "pm10_subindex",
        "no2_subindex",
        "o3_subindex",
    ]

    df["available_subindices"] = df[columns].notna().sum(axis=1)

    df["aqi_extended_estimate"] = df[columns].max(axis=1)

    # Require at least 3 pollutants and at least one PM.
    pm_available = df[
        ["pm25_subindex", "pm10_subindex"]
    ].notna().any(axis=1)

    valid = (df["available_subindices"] >= 3) & pm_available

    df.loc[~valid, "aqi_extended_estimate"] = np.nan

    output = DATA_DIR / f"{city}_hourly_extended_aqi.csv"
    df.to_csv(output)

    print(f"\n========== {city.upper()} ==========")
    print("Total hourly rows:", len(df))
    print(
        "Valid extended AQI estimates:",
        int(df["aqi_extended_estimate"].notna().sum())
    )
    print(
        "Minimum AQI:",
        df["aqi_extended_estimate"].min()
    )
    print(
        "Maximum AQI:",
        df["aqi_extended_estimate"].max()
    )
    print("Saved:", output)

print("\n=== EXTENDED AQI CALCULATION COMPLETE ===")

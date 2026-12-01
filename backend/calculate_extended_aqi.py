
from pathlib import Path

import numpy as np
import pandas as pd


DATA_DIR = Path(__file__).resolve().parent / "data" / "historical"

CITIES = [
    "visakhapatnam",
    "hyderabad",
    "delhi",
    "mumbai",
    "chennai",
    "bengaluru",
    "kolkata",
]

# CPCB-style AQI breakpoints.
# This is a provisional AQI calculation, not an official
# CPCB-certified AQI implementation.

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
    """Calculate a provisional pollutant AQI sub-index."""

    if pd.isna(value) or not np.isfinite(value) or value < 0:
        return np.nan

    breakpoints = BREAKPOINTS[pollutant]

    for i, (c_low, c_high, i_low, i_high) in enumerate(
        breakpoints
    ):
        # Continuous concentration boundaries avoid gaps
        # when the measured concentration has decimals.
        if i == 0:
            lower = c_low
        else:
            lower = breakpoints[i - 1][1]

        if lower <= value <= c_high:
            result = (
                i_low
                + (value - lower)
                * (i_high - i_low)
                / (c_high - lower)
            )

            return float(np.clip(result, 0, 500))

    if value > breakpoints[-1][1]:
        return 500.0

    return np.nan


def process_city(city):
    input_path = DATA_DIR / f"{city}_hourly_pollutants.csv"

    if not input_path.exists():
        print(f"Missing input file: {input_path}")
        return

    df = pd.read_csv(input_path)

    required_columns = [
        "timestamp",
        "pm25",
        "pm10",
        "no2",
        "o3",
    ]

    missing_columns = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing_columns:
        print(
            f"{city}: Missing columns: {missing_columns}"
        )
        return

    df["timestamp"] = pd.to_datetime(
        df["timestamp"],
        utc=True,
    )

    df = (
        df.set_index("timestamp")
        .sort_index()
        .asfreq("1h")
    )

    # Ensure pollutant columns contain numeric values.
    for pollutant in ["pm25", "pm10", "no2", "o3"]:
        df[pollutant] = pd.to_numeric(
            df[pollutant],
            errors="coerce",
        )

        # Negative concentrations are invalid.
        df.loc[df[pollutant] < 0, pollutant] = np.nan

    # Convert NO2 from ppb to micrograms per cubic metre.
    # Approximation assumes 25 degrees Celsius and 1 atm.
    df["no2_ugm3"] = (
        df["no2"] * (46.0055 / 24.45)
    )

    # Calculate 24-hour averages and observed-hour counts.
    # Minimum 16 observed hours is used provisionally.
    for pollutant in ["pm25", "pm10", "no2_ugm3"]:

        df[f"{pollutant}_observed_hours"] = (
            df[pollutant]
            .rolling(window=24, min_periods=1)
            .count()
        )

        df[f"{pollutant}_avg"] = (
            df[pollutant]
            .rolling(window=24, min_periods=16)
            .mean()
        )

    # Calculate 8-hour O3 average and observation count.
    # Minimum 6 observed hours is a project assumption.
    df["o3_observed_hours"] = (
        df["o3"]
        .rolling(window=8, min_periods=1)
        .count()
    )

    df["o3_avg"] = (
        df["o3"]
        .rolling(window=8, min_periods=6)
        .mean()
    )

    # Calculate pollutant sub-indices.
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

    subindex_columns = [
        "pm25_subindex",
        "pm10_subindex",
        "no2_subindex",
        "o3_subindex",
    ]

    # Count available pollutant sub-indices.
    df["available_subindices"] = (
        df[subindex_columns]
        .notna()
        .sum(axis=1)
    )

    # AQI is the maximum available sub-index.
    df["aqi_extended_estimate"] = (
        df[subindex_columns]
        .max(axis=1)
    )

    # Require at least three pollutant sub-indices,
    # including PM2.5 or PM10.
    pm_available = (
        df[["pm25_subindex", "pm10_subindex"]]
        .notna()
        .any(axis=1)
    )

    valid = (
        (df["available_subindices"] >= 3)
        & pm_available
    )

    df.loc[
        ~valid,
        "aqi_extended_estimate"
    ] = np.nan

    # Coverage quality labels.
    # "full" requires complete observation windows
    # for all four pollutants.
    full_coverage = (
        (df["pm25_observed_hours"] == 24)
        & (df["pm10_observed_hours"] == 24)
        & (df["no2_ugm3_observed_hours"] == 24)
        & (df["o3_observed_hours"] == 8)
    )

    df["aqi_coverage_quality"] = "insufficient"

    df.loc[
        valid,
        "aqi_coverage_quality"
    ] = "partial"

    df.loc[
        valid & full_coverage,
        "aqi_coverage_quality"
    ] = "full"

    # Save the generated data.
    output_path = (
        DATA_DIR / f"{city}_hourly_extended_aqi.csv"
    )

    df.to_csv(output_path)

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

    print("AQI coverage quality:")

    print(
        df["aqi_coverage_quality"]
        .value_counts()
        .to_string()
    )

    print("Saved:", output_path)


def main():
    print("=== EXTENDED AQI CALCULATION ===")

    total_valid = 0

    for city in CITIES:
        process_city(city)

        output_path = (
            DATA_DIR / f"{city}_hourly_extended_aqi.csv"
        )

        if output_path.exists():
            df = pd.read_csv(output_path)

            total_valid += int(
                df["aqi_extended_estimate"]
                .notna()
                .sum()
            )

    print("\nTOTAL VALID AQI:", total_valid)
    print("=== EXTENDED AQI CALCULATION COMPLETE ===")


if __name__ == "__main__":
    main()

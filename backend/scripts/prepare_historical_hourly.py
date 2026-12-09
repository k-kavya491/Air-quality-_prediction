
from pathlib import Path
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

POLLUTANTS = ["pm25", "pm10", "no2", "o3", "co"]

print("=== ALL CITY HOURLY PREPROCESSING ===")

for city in CITIES:
    print(f"\n========== {city.upper()} ==========")

    hourly_frames = []
    units_by_pollutant = {}

    for pollutant in POLLUTANTS:
        path = DATA_DIR / f"{city}_{pollutant}_raw.csv"

        if not path.exists():
            print(f"{pollutant}: file missing")
            continue

        df = pd.read_csv(path)

        df["timestamp"] = pd.to_datetime(
            df["timestamp"],
            utc=True,
            errors="coerce"
        )

        df[pollutant] = pd.to_numeric(
            df[pollutant],
            errors="coerce"
        )

        df = df.dropna(
            subset=["timestamp", pollutant]
        )

        if df.empty:
            print(f"{pollutant}: no valid records")
            continue

        units = df["unit"].dropna().unique()

        if len(units) != 1:
            raise ValueError(
                f"{city} {pollutant}: "
                f"unexpected units {units}"
            )

        units_by_pollutant[pollutant] = units[0]
        print(f"{pollutant} unit: {units[0]}")

        df = df.set_index("timestamp")

        hourly = df[pollutant].resample("1h").agg(
            ["mean", "count"]
        )

        hourly.loc[
            hourly["count"] < 3, "mean"
        ] = float("nan")

        hourly = hourly[["mean"]].rename(
            columns={"mean": pollutant}
        )

        hourly_frames.append(hourly)

    if not hourly_frames:
        print("No valid pollutant data found")
        continue

    combined = pd.concat(hourly_frames, axis=1)

    combined.index.name = "timestamp"
    combined = combined.sort_index()

    # Keep the five pollutant columns in a fixed order.
    combined = combined.reindex(columns=POLLUTANTS)

    output = DATA_DIR / f"{city}_hourly_pollutants.csv"
    combined.to_csv(output)

    print("\n=== HOURLY DATA SUMMARY ===")
    print("Total hourly slots:", len(combined))

    print(
        "Hours with all 5 pollutants:",
        combined.dropna().shape[0]
    )

    print("\nNon-missing hours per pollutant:")
    print(combined.notna().sum())

    print("\nMissing hours per pollutant:")
    print(combined.isna().sum())

    print("\nSaved to:", output)

print("\n=== ALL CITY PREPROCESSING FINISHED ===")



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

for city in CITIES:
    raw_path = DATA_DIR / f"{city}_hourly_pollutants.csv"
    aqi_path = DATA_DIR / f"{city}_hourly_pm_aqi_estimate.csv"

    raw = pd.read_csv(raw_path)
    aqi = pd.read_csv(aqi_path)

    for frame in (raw, aqi):
        frame["timestamp"] = pd.to_datetime(
            frame["timestamp"], utc=True
        )

    raw = (
        raw.set_index("timestamp")
        .sort_index()
        .asfreq("1h")
    )

    aqi = aqi.set_index("timestamp").sort_index()

    for pollutant in ["pm25", "pm10"]:
        aqi[f"{pollutant}_observed_hours"] = (
            raw[pollutant]
            .rolling(24, min_periods=1)
            .count()
            .reindex(aqi.index)
        )

    aqi["both_pm_24h_complete"] = (
        (aqi["pm25_observed_hours"] == 24)
        & (aqi["pm10_observed_hours"] == 24)
    )

    aqi["both_pm_16h_available"] = (
        (aqi["pm25_observed_hours"] >= 16)
        & (aqi["pm10_observed_hours"] >= 16)
    )

    output = DATA_DIR / f"{city}_hourly_aqi_with_coverage.csv"
    aqi.to_csv(output)

    print(f"\n{city.upper()}")
    print("AQI rows:", aqi["aqi_pm_estimate"].notna().sum())
    print(
        "Complete 24-hour PM coverage:",
        aqi["both_pm_24h_complete"].sum()
    )
    print("Saved:", output)

print("\n=== AQI COVERAGE FILES CREATED ===")

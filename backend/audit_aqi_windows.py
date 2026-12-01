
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


def longest_missing_run(values):
    longest = 0
    current = 0

    for value in values:
        if pd.isna(value):
            current += 1
            longest = max(longest, current)
        else:
            current = 0

    return longest


def audit_city(city):
    path = DATA_DIR / f"{city}_hourly_extended_aqi.csv"

    df = pd.read_csv(path, parse_dates=["timestamp"])
    df = df.sort_values("timestamp").set_index("timestamp")
    df = df.asfreq("1h")

    pollutants = {
        "pm25": 24,
        "pm10": 24,
        "no2": 24,
        "o3": 8,
    }

    valid = df["aqi_extended_estimate"].notna()

    long_gap_count = 0
    audited = 0

    for i in range(len(df)):
        if not valid.iloc[i]:
            continue

        audited += 1
        has_long_gap = False

        for pollutant, window_size in pollutants.items():
            if i < window_size - 1:
                continue

            # Only assess pollutants whose sub-index
            # contributes to the available AQI calculation.
            if pd.isna(df[f"{pollutant}_subindex"].iloc[i]):
                continue

            window = df[pollutant].iloc[
                i - window_size + 1:i + 1
            ]

            if longest_missing_run(window) >= 3:
                has_long_gap = True

        if has_long_gap:
            long_gap_count += 1

    print(f"\n{city.upper()}")
    print("Valid AQI estimates:", audited)
    print("Estimates with a 3+ hour gap:", long_gap_count)
    print(
        "Estimates without a detected 3+ hour gap:",
        audited - long_gap_count
    )


print("=== AQI WINDOW GAP AUDIT ===")

for city in CITIES:
    audit_city(city)

print("\n=== AUDIT COMPLETE ===")

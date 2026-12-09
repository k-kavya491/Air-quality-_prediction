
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

WINDOWS = {
    "pm25": 24,
    "pm10": 24,
    "no2": 24,
    "o3": 8,
}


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


def process_city(city):
    input_path = DATA_DIR / f"{city}_hourly_extended_aqi.csv"

    df = pd.read_csv(input_path, parse_dates=["timestamp"])
    df = df.sort_values("timestamp").set_index("timestamp")
    df = df.asfreq("1h")

    df["aqi_long_gap_flag"] = False

    valid = df["aqi_extended_estimate"].notna()

    for i in range(len(df)):
        if not valid.iloc[i]:
            continue

        for pollutant, window_size in WINDOWS.items():
            subindex = f"{pollutant}_subindex"

            if pd.isna(df[subindex].iloc[i]):
                continue

            if i < window_size - 1:
                continue

            window = df[pollutant].iloc[
                i - window_size + 1:i + 1
            ]

            if longest_missing_run(window) >= 3:
                df.iloc[
                    i,
                    df.columns.get_loc("aqi_long_gap_flag")
                ] = True
                break

    # Preserve all original values.
    # Flagged rows are not automatically deleted.
    df["aqi_training_eligible"] = (
        valid & ~df["aqi_long_gap_flag"]
    )

    output_path = (
        DATA_DIR / f"{city}_hourly_quality_filtered_aqi.csv"
    )

    df.to_csv(output_path)

    print(f"\n{city.upper()}")
    print("Valid AQI:", int(valid.sum()))
    print(
        "Long-gap flagged:",
        int((valid & df["aqi_long_gap_flag"]).sum())
    )
    print(
        "Provisionally eligible:",
        int(df["aqi_training_eligible"].sum())
    )
    print("Saved:", output_path)


print("=== QUALITY-FILTERED AQI PREPARATION ===")

for city in CITIES:
    process_city(city)

print("\n=== PREPARATION COMPLETE ===")

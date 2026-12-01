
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

LOOKBACK = 24
HORIZONS = [1, 3, 6, 24]

total_sequences = 0

print("=== QUALITY-FILTERED SEQUENCE CHECK ===")

for city in CITIES:
    path = DATA_DIR / f"{city}_hourly_quality_filtered_aqi.csv"

    df = pd.read_csv(path, parse_dates=["timestamp"])
    df = df.sort_values("timestamp").set_index("timestamp")
    df = df.asfreq("1h")

    aqi = pd.to_numeric(
        df["aqi_extended_estimate"],
        errors="coerce"
    )

    eligible = (
        df["aqi_training_eligible"]
        .fillna(False)
        .astype(bool)
    )

    valid_sequences = 0

    for end in range(
        LOOKBACK - 1,
        len(df) - max(HORIZONS)
    ):
        input_window = aqi.iloc[
            end - LOOKBACK + 1:end + 1
        ]

        input_quality = eligible.iloc[
            end - LOOKBACK + 1:end + 1
        ]

        future_positions = [
            end + horizon for horizon in HORIZONS
        ]

        future_aqi = aqi.iloc[future_positions]
        future_quality = eligible.iloc[future_positions]

        if (
            input_window.notna().all()
            and input_quality.all()
            and future_aqi.notna().all()
            and future_quality.all()
        ):
            valid_sequences += 1

    total_sequences += valid_sequences

    print(f"{city.upper()}: {valid_sequences} sequences")

print("\nTOTAL QUALITY-FILTERED SEQUENCES:", total_sequences)
print("=== CHECK COMPLETE ===")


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

print("=== EXTENDED AQI SEQUENCE CHECK ===")

for city in CITIES:
    path = DATA_DIR / f"{city}_hourly_extended_aqi.csv"

    df = pd.read_csv(path, parse_dates=["timestamp"])
    df = df.sort_values("timestamp").set_index("timestamp")
    df = df.asfreq("1h")

    aqi = pd.to_numeric(
        df["aqi_extended_estimate"], errors="coerce"
    )

    valid_sequences = 0

    for end in range(LOOKBACK - 1, len(df) - max(HORIZONS)):
        input_window = aqi.iloc[
            end - LOOKBACK + 1:end + 1
        ]

        future_targets = [
            aqi.iloc[end + h] for h in HORIZONS
        ]

        if (
            input_window.notna().all()
            and all(pd.notna(v) for v in future_targets)
        ):
            valid_sequences += 1

    total_sequences += valid_sequences

    print(f"{city.upper()}: {valid_sequences} sequences")

print("\nTOTAL VALID SEQUENCES:", total_sequences)
print("=== CHECK COMPLETE ===")

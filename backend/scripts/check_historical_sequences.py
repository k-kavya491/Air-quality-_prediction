

from pathlib import Path
import pandas as pd

# Historical data directory
DATA_DIR = Path("data/historical")

# All seven AirSense cities
CITIES = [
    "visakhapatnam",
    "hyderabad",
    "delhi",
    "mumbai",
    "chennai",
    "bengaluru",
    "kolkata",
]

# Pollutants used for forecasting
POLLUTANTS = [
    "pm25",
    "pm10",
    "no2",
    "o3",
    "co",
]

# LSTM / GRU configuration
LOOKBACK = 24
HORIZONS = [1, 3, 6, 24]

print("=== HISTORICAL SEQUENCE READINESS ===")

total_input_windows = 0
total_future_windows = 0

for city in CITIES:

    # Read interpolated hourly pollutant data
    path = DATA_DIR / f"{city}_hourly_interpolated.csv"

    if not path.exists():
        print(f"\n{city.upper()}")
        print("ERROR: Interpolated file not found")
        continue

    df = pd.read_csv(path)

    # Convert timestamps to UTC
    df["timestamp"] = pd.to_datetime(
        df["timestamp"],
        utc=True,
        errors="coerce"
    )

    df = df.dropna(subset=["timestamp"])

    # Sort timestamps and remove duplicates
    df = df.set_index("timestamp").sort_index()

    df = df[~df.index.duplicated(keep="first")]

    # Ensure continuous hourly timestamps
    df = df.asfreq("1h")

    # Check required pollutant columns
    missing_columns = [
        p for p in POLLUTANTS
        if p not in df.columns
    ]

    if missing_columns:
        print(f"\n{city.upper()}")
        print("Missing columns:", missing_columns)
        continue

    # True when all five pollutants are available
    valid = df[POLLUTANTS].notna().all(axis=1)

    input_windows = 0
    future_windows = 0

    # Check each 24-hour input sequence
    for end in range(LOOKBACK - 1, len(df)):

        start = end - LOOKBACK + 1

        # Require all 24 input hours to be complete
        if not valid.iloc[start:end + 1].all():
            continue

        input_windows += 1

        # Check pollutant availability at future horizons
        future_available = all(
            end + horizon < len(df)
            and valid.iloc[end + horizon]
            for horizon in HORIZONS
        )

        if future_available:
            future_windows += 1

    total_input_windows += input_windows
    total_future_windows += future_windows

    print(f"\n========== {city.upper()} ==========")
    print("Total hourly slots:", len(df))
    print("Complete hourly records:", int(valid.sum()))
    print("Valid 24-hour input windows:", input_windows)
    print(
        "Windows with all future pollutant horizons:",
        future_windows
    )

print("\n========== FINAL SUMMARY ==========")
print("Total valid input windows:", total_input_windows)
print(
    "Total windows with future pollutant data:",
    total_future_windows
)

print("\n=== SEQUENCE VALIDATION COMPLETE ===")

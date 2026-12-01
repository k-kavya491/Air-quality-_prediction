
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

print("=== PM ROLLING COVERAGE CHECK ===")

for city in CITIES:
    path = DATA_DIR / f"{city}_hourly_pollutants.csv"

    df = pd.read_csv(path)

    df["timestamp"] = pd.to_datetime(
        df["timestamp"],
        utc=True
    )

    df = (
        df.set_index("timestamp")
        .sort_index()
    )

    df = df[~df.index.duplicated(keep="first")]
    df = df.asfreq("1h")

    pm25_count = df["pm25"].rolling(
        window=24,
        min_periods=1
    ).count()

    pm10_count = df["pm10"].rolling(
        window=24,
        min_periods=1
    ).count()

    both_24 = (
        (pm25_count == 24) &
        (pm10_count == 24)
    )

    both_16 = (
        (pm25_count >= 16) &
        (pm10_count >= 16)
    )

    print(f"\n========== {city.upper()} ==========")
    print("Both PM pollutants, 24/24 hours:", int(both_24.sum()))
    print("Both PM pollutants, >=16/24 hours:", int(both_16.sum()))
    print(
        "Both PM pollutants, 16-23 hours:",
        int((both_16 & ~both_24).sum())
    )

print("\n=== COVERAGE CHECK COMPLETE ===")

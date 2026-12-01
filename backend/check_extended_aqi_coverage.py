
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

print("=== EXTENDED AQI COVERAGE CHECK ===")

for city in CITIES:
    path = DATA_DIR / f"{city}_hourly_pollutants.csv"

    df = pd.read_csv(path, parse_dates=["timestamp"])
    df = df.sort_values("timestamp").set_index("timestamp")
    df = df.asfreq("1h")

    for pollutant in ["pm25", "pm10", "no2"]:
        df[f"{pollutant}_count"] = (
            df[pollutant].rolling(24, min_periods=1).count()
        )

    df["o3_count"] = df["o3"].rolling(
        8, min_periods=1
    ).count()

    print(f"\n{city.upper()}")

    for pollutant in ["pm25", "pm10", "no2"]:
        count = df[f"{pollutant}_count"]
        print(
            f"{pollutant}: "
            f"18+ hours = {(count >= 18).sum()}, "
            f"24 hours = {(count == 24).sum()}"
        )

    print(
        f"o3: "
        f"6+ hours = {(df['o3_count'] >= 6).sum()}, "
        f"8 hours = {(df['o3_count'] == 8).sum()}"
    )

print("\n=== COVERAGE CHECK COMPLETE ===")

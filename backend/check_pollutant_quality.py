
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

print("=== POLLUTANT DATA QUALITY CHECK ===")

for city in CITIES:
    print(f"\n========== {city.upper()} ==========")

    for pollutant in POLLUTANTS:
        path = DATA_DIR / f"{city}_{pollutant}_raw.csv"

        df = pd.read_csv(path)
        values = pd.to_numeric(
            df[pollutant], errors="coerce"
        )

        units = df["unit"].dropna().unique()
        sensors = df["sensor_id"].dropna().unique()

        print(
            f"{pollutant}: "
            f"records={values.notna().sum()}, "
            f"min={values.min():.2f}, "
            f"max={values.max():.2f}, "
            f"unit={list(units)}, "
            f"sensors={list(sensors)}"
        )

print("\n=== QUALITY CHECK COMPLETE ===")


from pathlib import Path
import pandas as pd
import numpy as np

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

print("=== HISTORICAL PM AQI VALIDATION ===")

total_valid = 0

for city in CITIES:
    path = DATA_DIR / f"{city}_hourly_pm_aqi_estimate.csv"

    df = pd.read_csv(path)
    aqi = pd.to_numeric(
        df["aqi_pm_estimate"],
        errors="coerce"
    )

    valid = aqi.notna() & np.isfinite(aqi) & aqi.between(0, 500)

    print(f"\n========== {city.upper()} ==========")
    print("Total rows:", len(df))
    print("Valid AQI estimates:", int(valid.sum()))
    print("Missing AQI estimates:", int(aqi.isna().sum()))
    print(
        "Invalid AQI estimates:",
        int((aqi.notna() & ~valid).sum())
    )
    print("Minimum AQI:", aqi.min())
    print("Maximum AQI:", aqi.max())

    total_valid += int(valid.sum())

print("\nTOTAL VALID PM AQI ESTIMATES:", total_valid)
print("=== VALIDATION COMPLETE ===")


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

total_valid = 0

print("=== EXTENDED AQI VALIDATION ===")

for city in CITIES:
    path = DATA_DIR / f"{city}_hourly_extended_aqi.csv"

    df = pd.read_csv(path)

    aqi = pd.to_numeric(
        df["aqi_extended_estimate"],
        errors="coerce"
    )

    valid = aqi.notna().sum()
    missing = aqi.isna().sum()
    invalid = ((aqi < 0) | (aqi > 500)).sum()

    total_valid += valid

    print(f"\n{city.upper()}")
    print("Total rows:", len(df))
    print("Valid AQI:", valid)
    print("Missing AQI:", missing)
    print("Out-of-range AQI:", invalid)

    if "available_subindices" in df.columns:
        print(
            "Pollutant counts:",
            df.loc[aqi.notna(), "available_subindices"]
            .value_counts()
            .sort_index()
            .to_dict()
        )

print("\nTOTAL VALID AQI:", total_valid)
print("=== VALIDATION COMPLETE ===")

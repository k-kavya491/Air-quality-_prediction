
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

# Concentration boundaries from the CPCB AQI table.
BOUNDARIES = {
    "pm25_avg": [30, 60, 90, 120, 250, 500],
    "pm10_avg": [50, 100, 250, 350, 430, 600],
    "no2_ugm3_avg": [40, 80, 180, 280, 400, 1000],
    "o3_avg": [50, 100, 168, 208, 748, 1000],
}

print("=== AQI BREAKPOINT DIAGNOSTIC ===")

for city in CITIES:
    path = DATA_DIR / f"{city}_hourly_extended_aqi.csv"
    df = pd.read_csv(path)

    print(f"\n{city.upper()}")

    for column, boundaries in BOUNDARIES.items():
        values = pd.to_numeric(df[column], errors="coerce")
        valid = values.dropna()

        # Count concentrations within 1 concentration unit
        # of any breakpoint.
        near_boundary = valid.apply(
            lambda x: any(
                abs(x - boundary) <= 1
                for boundary in boundaries
            )
        )

        print(
            f"{column}: "
            f"valid={len(valid)}, "
            f"near_breakpoint={int(near_boundary.sum())}"
        )

print("\n=== DIAGNOSTIC COMPLETE ===")

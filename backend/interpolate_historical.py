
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

for city in CITIES:
    path = DATA_DIR / f"{city}_hourly_pollutants.csv"

    df = pd.read_csv(path)
    df["timestamp"] = pd.to_datetime(
        df["timestamp"], utc=True
    )

    df = (
        df.set_index("timestamp")
        .sort_index()
        .asfreq("1h")
    )

    before = df[POLLUTANTS].notna().all(axis=1).sum()

    for pollutant in POLLUTANTS:
        original = df[pollutant]

        # Fill only complete interior gaps of at most 2 hours.
        interpolated = original.interpolate(
            method="time",
            limit=2,
            limit_area="inside"
        )

        # Identify entire missing runs.
        missing = original.isna()
        groups = missing.ne(missing.shift()).cumsum()
        run_length = missing.groupby(groups).transform("sum")

        # Restore all gaps longer than 2 hours.
        interpolated[missing & (run_length > 2)] = float("nan")

        df[pollutant] = interpolated

    after = df[POLLUTANTS].notna().all(axis=1).sum()

    output = DATA_DIR / f"{city}_hourly_interpolated.csv"
    df.to_csv(output)

    print(f"\n{city.upper()}")
    print("Complete hours before:", before)
    print("Complete hours after:", after)
    print("Additional complete hours:", after - before)
    print("Saved:", output)

print("\n=== SHORT-GAP INTERPOLATION COMPLETE ===")

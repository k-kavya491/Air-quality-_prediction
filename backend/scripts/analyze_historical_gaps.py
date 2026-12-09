
from pathlib import Path
import pandas as pd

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
    path = Path("data/historical") / (
        f"{city}_hourly_pollutants.csv"
    )

    df = pd.read_csv(path, parse_dates=["timestamp"])
    df["timestamp"] = pd.to_datetime(
        df["timestamp"], utc=True
    )

    df = (
        df.set_index("timestamp")
        .sort_index()
        .asfreq("1h")
    )

    print(f"\n========== {city.upper()} ==========")

    for pollutant in POLLUTANTS:
        missing = df[pollutant].isna()

        groups = missing.ne(missing.shift()).cumsum()
        gap_lengths = missing.groupby(groups).sum()
        gaps = gap_lengths[gap_lengths > 0]

        short = (gaps <= 2).sum()
        medium = ((gaps >= 3) & (gaps <= 6)).sum()
        long = (gaps > 6).sum()

        print(
            f"{pollutant}: "
            f"short={short}, "
            f"medium={medium}, "
            f"long={long}, "
            f"longest={gaps.max() if len(gaps) else 0}h"
        )


from pathlib import Path
import pandas as pd

df = pd.read_csv(
    "data/environment_cleaned.csv",
    parse_dates=["_time"]
)

# Sort readings by location and timestamp
df = df.sort_values(
    ["location_key", "_time"]
).reset_index(drop=True)

# Remove duplicate location/timestamp pairs
df = df.drop_duplicates(
    subset=["location_key", "_time"],
    keep="last"
)

# Calculate time intervals between observations
df["time_gap_minutes"] = (
    df.groupby("location_key")["_time"]
    .diff()
    .dt.total_seconds()
    .div(60)
)

output_dir = Path("data/timeseries")
output_dir.mkdir(parents=True, exist_ok=True)

# Save all locations together
df.to_csv(
    output_dir / "environment_timeseries.csv",
    index=False
)

# Summarize sampling frequency by location
summary = df.groupby("location_key").agg(
    records=("aqi", "count"),
    first_reading=("_time", "min"),
    last_reading=("_time", "max"),
    median_gap_minutes=("time_gap_minutes", "median"),
    maximum_gap_minutes=("time_gap_minutes", "max"),
)

print("\n=== TIME-SERIES SUMMARY ===")
print(summary.to_string())

print("\n=== DATASET STATUS ===")
print("Total records:", len(df))
print("Unique locations:", df["location_key"].nunique())
print("Saved to:", output_dir / "environment_timeseries.csv")

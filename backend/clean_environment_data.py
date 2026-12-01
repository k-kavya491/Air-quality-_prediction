
from pathlib import Path

import numpy as np
import pandas as pd

from db.influx_client import client

query = """
from(bucket: "aqi_readings")
  |> range(start: -30d)
  |> filter(fn: (r) => r._measurement == "environmental_readings")
  |> pivot(
      rowKey: ["_time", "location_key"],
      columnKey: ["_field"],
      valueColumn: "_value"
  )
  |> sort(columns: ["_time"])
"""

tables = client.query_api().query(query)
rows = [
    record.values
    for table in tables
    for record in table.records
]

if not rows:
    raise SystemExit("No environmental records found.")

df = pd.DataFrame(rows)

# Remove query metadata, not environmental measurements
metadata = [
    "result", "table", "_start", "_stop",
    "_measurement"
]
df = df.drop(columns=metadata, errors="ignore")

# Parse timestamps
df["_time"] = pd.to_datetime(
    df["_time"], utc=True, errors="coerce"
)

df = df.dropna(subset=["_time", "location_key", "aqi"])

# Replace invalid numeric values with missing values
nonnegative = [
    "aqi", "pollutant_pm25", "pollutant_pm10",
    "pollutant_no2", "pollutant_o3", "pollutant_co",
    "wind_speed_mps", "current_speed_kmh",
    "free_flow_speed_kmh",
    "current_travel_time_seconds",
    "free_flow_travel_time_seconds"
]

for col in nonnegative:
    if col in df.columns:
        df.loc[df[col] < 0, col] = np.nan

df.loc[
    ~df["humidity_percent"].between(0, 100),
    "humidity_percent"
] = np.nan

# Remove duplicate records for the same location and time
df = df.drop_duplicates(
    subset=["location_key", "_time"],
    keep="last"
)

# Sort chronologically within each location
df = df.sort_values(
    ["location_key", "_time"]
).reset_index(drop=True)

# Mark missing traffic measurements explicitly
traffic_columns = [
    "current_speed_kmh",
    "free_flow_speed_kmh",
    "current_travel_time_seconds",
    "free_flow_travel_time_seconds",
    "confidence"
]

df["traffic_data_missing"] = (
    df[traffic_columns].isna().any(axis=1)
).astype(int)

# Preserve missing traffic values as NaN.
# We will decide how to impute them after the
# chronological train/validation/test split.

output_dir = Path("data")
output_dir.mkdir(exist_ok=True)

output_file = output_dir / "environment_cleaned.csv"
df.to_csv(output_file, index=False)

print("Original records:", len(rows))
print("Cleaned records:", len(df))
print("Remaining missing values:")
print(df.isna().sum().to_string())
print("Saved to:", output_file)

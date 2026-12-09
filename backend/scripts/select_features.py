
from pathlib import Path
import pandas as pd

df = pd.read_csv(
    "data/timeseries/environment_timeseries.csv",
    parse_dates=["_time"]
)

# Historical measurements available to the model
features = [
    "aqi",
    "pollutant_pm25",
    "pollutant_pm10",
    "pollutant_no2",
    "pollutant_o3",
    "pollutant_co",
    "temperature_c",
    "humidity_percent",
    "wind_speed_mps",
    "current_speed_kmh",
    "free_flow_speed_kmh",
    "traffic_data_missing",
]

# The eventual target is AQI at a future timestamp.
target = "aqi"

required = ["_time", "location_key"] + features

missing = [col for col in required if col not in df.columns]
if missing:
    raise ValueError(f"Missing required columns: {missing}")

selected = df[required].copy()

selected = selected.sort_values(
    ["location_key", "_time"]
).reset_index(drop=True)

output = Path("data/timeseries/selected_features.csv")
selected.to_csv(output, index=False)

print("\n=== FEATURE SELECTION ===")
print("Input feature count:", len(features))
print("Input features:", features)
print("Future prediction target:", target)
print("Records:", len(selected))
print("Missing values:")
print(selected.isna().sum().to_string())
print("Saved to:", output)

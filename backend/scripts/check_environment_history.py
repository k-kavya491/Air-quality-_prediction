from db.influx_client import client

query = '''
from(bucket: "aqi_readings")
  |> range(start: -30d)
  |> filter(fn: (r) => r._measurement == "environmental_readings")
  |> pivot(
      rowKey: ["_time", "location_key"],
      columnKey: ["_field"],
      valueColumn: "_value"
  )
  |> sort(columns: ["_time"])
'''

tables = client.query_api().query(query)

rows = [
    record.values
    for table in tables
    for record in table.records
]

print("Total environmental records:", len(rows))

for row in rows[:5]:
    print("------------------------")
    print("Timestamp:", row.get("_time"))
    print("Location:", row.get("location_key"))
    print("AQI:", row.get("aqi"))
    print("PM2.5:", row.get("pollutant_pm25"))
    print("PM10:", row.get("pollutant_pm10"))
    print("Temperature:", row.get("temperature_c"))
    print("Humidity:", row.get("humidity_percent"))
    print("Wind speed:", row.get("wind_speed_mps"))
    print("Traffic speed:", row.get("current_speed_kmh"))
import pandas as pd

df = pd.DataFrame(rows)

print("\n=== DATASET SHAPE ===")
print(df.shape)

print("\n=== COLUMN NAMES ===")
print(df.columns.tolist())

print("\n=== DATA TYPES ===")
print(df.dtypes.to_string())

print("\n=== MISSING VALUES ===")
print(df.isnull().sum().to_string())

print("\n=== UNIQUE LOCATIONS ===")
print(df["location_key"].value_counts().to_string())

print("\n=== TIME RANGE ===")
print("Earliest:", df["_time"].min())
print("Latest:", df["_time"].max())

print("\n=== EXACT DUPLICATE ROWS ===")
print(df.duplicated().sum())
print("\n=== DATA QUALITY CHECK ===")

# Invalid negative measurements
nonnegative_columns = [
    "aqi",
    "pollutant_pm25",
    "pollutant_pm10",
    "pollutant_no2",
    "pollutant_o3",
    "pollutant_co",
    "wind_speed_mps",
    "current_speed_kmh",
    "free_flow_speed_kmh",
    "current_travel_time_seconds",
    "free_flow_travel_time_seconds",
]

for col in nonnegative_columns:
    if col in df.columns:
        invalid = (df[col] < 0).sum()
        print(f"{col}: {invalid} negative values")

# Humidity should be between 0 and 100%
invalid_humidity = (
    (df["humidity_percent"] < 0) |
    (df["humidity_percent"] > 100)
).sum()

print("Invalid humidity values:", invalid_humidity)

# Check timestamps
timestamps = pd.to_datetime(
    df["_time"], utc=True, errors="coerce"
)

print("Invalid timestamps:", timestamps.isna().sum())

# Check repeated measurements at the same location and timestamp
duplicates = df.duplicated(
    subset=["location_key", "_time"]
).sum()

print("Duplicate location/timestamp records:", duplicates)

# Check location coordinates
invalid_coordinates = (
    ~df["latitude"].between(-90, 90) |
    ~df["longitude"].between(-180, 180)
).sum()

print("Invalid coordinates:", invalid_coordinates)

# Check traffic missing values
traffic_columns = [
    "current_speed_kmh",
    "free_flow_speed_kmh",
    "current_travel_time_seconds",
    "free_flow_travel_time_seconds",
    "confidence",
]

print("\nMissing traffic measurements:")
print(df[traffic_columns].isna().sum())

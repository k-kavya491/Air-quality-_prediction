
import pandas as pd

df = pd.read_csv(
    "data/environment_cleaned.csv",
    parse_dates=["_time"]
)

print("\n=== DATASET SUMMARY ===")
print("Total records:", len(df))
print("Locations:", df["location_key"].nunique())

print("\n=== AQI STATISTICS ===")
print(df["aqi"].describe().round(2))

print("\n=== AQI BY LOCATION ===")
summary = df.groupby("location_key")["aqi"].agg(
    ["count", "min", "max", "mean", "std"]
).round(2)

print(summary.to_string())

print("\n=== RECORDS BY DATE ===")
df["date"] = df["_time"].dt.date

print(
    df.groupby("date")
    .size()
    .to_string()
)

print("\n=== TIME COVERAGE BY LOCATION ===")
coverage = df.groupby("location_key")["_time"].agg(
    ["min", "max"]
)

print(coverage.to_string())

print("\n=== AQI FEATURE CORRELATIONS ===")

features = [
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
]

correlations = (
    df[["aqi"] + features]
    .corr(method="pearson")["aqi"]
    .drop("aqi")
    .sort_values(ascending=False)
)

print(correlations.round(3).to_string())

print("\n=== CORRELATIONS BY LOCATION ===")

for location, group in df.groupby("location_key"):
    if len(group) < 5:
        continue

    print(f"\nLocation: {location}")
    print("Records:", len(group))

    local_corr = (
        group[["aqi"] + features]
        .corr(method="pearson")["aqi"]
        .drop("aqi")
        .sort_values(ascending=False)
    )

    print(local_corr.round(3).to_string())



from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

df = pd.read_csv(
    "data/environment_cleaned.csv",
    parse_dates=["_time"]
)

output = Path("data/graphs")
output.mkdir(parents=True, exist_ok=True)

city_names = {
    "12.9716,77.5946": "Bengaluru",
    "13.0827,80.2707": "Chennai",
    "17.3850,78.4867": "Hyderabad",
    "17.6868,83.2183": "Visakhapatnam",
    "17.6868,83.2185": "Visakhapatnam",
    "19.0760,72.8777": "Mumbai",
    "22.5726,88.3639": "Kolkata",
    "28.6139,77.2090": "Delhi",
}

df["city"] = df["location_key"].map(city_names)

# Graph 1: Average AQI by city
city_aqi = df.groupby("city")["aqi"].mean().sort_values()

plt.figure(figsize=(10, 5))
city_aqi.plot(kind="bar")
plt.title("Average AQI by City")
plt.ylabel("Average AQI")
plt.xlabel("City")
plt.xticks(rotation=35, ha="right")
plt.tight_layout()
plt.savefig(output / "average_aqi_by_city.png", dpi=150)
plt.close()

# Graph 2: AQI trends by city
plt.figure(figsize=(12, 6))

for city, group in df.groupby("city"):
    group = group.sort_values("_time")
    plt.plot(
        group["_time"],
        group["aqi"],
        marker="o",
        markersize=3,
        label=city
    )

plt.title("Historical AQI Trends")
plt.xlabel("Timestamp (UTC)")
plt.ylabel("AQI")
plt.legend()
plt.xticks(rotation=30)
plt.tight_layout()
plt.savefig(output / "aqi_trends.png", dpi=150)
plt.close()

# Graph 3: AQI correlations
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
    .corr()["aqi"]
    .drop("aqi")
    .sort_values()
)

plt.figure(figsize=(10, 6))
correlations.plot(kind="barh")
plt.title("AQI Correlation with Environmental Features")
plt.xlabel("Pearson Correlation")
plt.xlim(-1, 1)
plt.tight_layout()
plt.savefig(output / "aqi_correlations.png", dpi=150)
plt.close()

print("All 3 graphs generated successfully.")
print("Saved in:", output.resolve())

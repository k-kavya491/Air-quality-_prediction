
import pandas as pd

df = pd.read_csv(
    "data/timeseries/selected_features.csv",
    parse_dates=["_time"]
)

df["hour"] = df["_time"].dt.floor("h")

print("\n=== HOURLY DATA AVAILABILITY ===")

for location, group in df.groupby("location_key"):
    observed = group["hour"].drop_duplicates().sort_values()

    if observed.empty:
        continue

    total_hours = int(
        (observed.iloc[-1] - observed.iloc[0])
        / pd.Timedelta(hours=1)
    ) + 1

    print(f"\nLocation: {location}")
    print("Records:", len(group))
    print("Distinct observed hours:", len(observed))
    print("Hours in time span:", total_hours)
    print("Missing hourly slots:", total_hours - len(observed))

print("\nRequired input: 24 consecutive hourly readings")
print("Required future targets: 1, 3, 6, 24 hours")


from datetime import datetime, timedelta, timezone
from pathlib import Path
import time

import pandas as pd

from ingestion.openaq_client import get_sensor_measurements

# Sensor IDs discovered from OpenAQ.
# Each city uses one monitoring station.
CITY_SENSORS = {
    "hyderabad": {
        "pm25": 12235583,
        "pm10": 12235582,
        "no2": 12235580,
        "o3": 12235581,
        "co": 12235578,
    },
    "delhi": {
        "pm25": 12234787,
        "pm10": 12234786,
        "no2": 12234784,
        "o3": 12234785,
        "co": 12234782,
    },
    "mumbai": {
        "pm25": 12235926,
        "pm10": 12235925,
        "no2": 12235923,
        "o3": 12235924,
        "co": 12235921,
    },
    "chennai": {
        "pm25": 12235653,
        "pm10": 12235652,
        "no2": 12235650,
        "o3": 12235651,
        "co": 12235648,
    },
    "bengaluru": {
        "pm25": 12235361,
        "pm10": 12235360,
        "no2": 12235358,
        "o3": 12235359,
        "co": 12235262,
    },
    "kolkata": {
        "pm25": 12235887,
        "pm10": 12235886,
        "no2": 12235884,
        "o3": 12235885,
        "co": 12235882,
    },
}

DAYS = 30
LIMIT = 1000

end = datetime.now(timezone.utc)
start = end - timedelta(days=DAYS)

output = Path("data/historical")
output.mkdir(parents=True, exist_ok=True)

print("=== ALL CITY HISTORICAL DOWNLOAD ===")

for city, sensors in CITY_SENSORS.items():
    print(f"\n========== {city.upper()} ==========")

    for pollutant, sensor_id in sensors.items():
        file_path = output / f"{city}_{pollutant}_raw.csv"

        if file_path.exists():
            print(f"{pollutant}: file exists, skipping")
            continue

        rows = []
        current = start

        print(f"\nDownloading {city} {pollutant}...")

        try:
            while current < end:
                next_day = min(
                    current + timedelta(days=1),
                    end
                )

                records = get_sensor_measurements(
                    sensor_id,
                    datetime_from=current.isoformat(),
                    datetime_to=next_day.isoformat(),
                    limit=LIMIT,
                )

                if len(records) >= LIMIT:
                    raise RuntimeError(
                        "Daily result limit reached; "
                        "pagination required"
                    )

                for record in records:
                    period = record.get("period") or {}
                    date_info = period.get("datetimeFrom") or {}
                    parameter = record.get("parameter") or {}

                    rows.append({
                        "timestamp": date_info.get("utc"),
                        pollutant: record.get("value"),
                        "unit": parameter.get("units"),
                        "sensor_id": sensor_id,
                    })

                print(
                    current.date(),
                    ":",
                    len(records),
                    "records"
                )

                current = next_day
                time.sleep(0.5)

            df = pd.DataFrame(
                rows,
                columns=[
                    "timestamp",
                    pollutant,
                    "unit",
                    "sensor_id",
                ]
            )

            if not df.empty:
                df["timestamp"] = pd.to_datetime(
                    df["timestamp"],
                    utc=True,
                    errors="coerce"
                )

                df[pollutant] = pd.to_numeric(
                    df[pollutant],
                    errors="coerce"
                )

                df = df.dropna(
                    subset=["timestamp", pollutant]
                )

                df = df[df[pollutant] >= 0]

                df = df.drop_duplicates(
                    subset=["timestamp", "sensor_id"]
                )

                df = df.sort_values("timestamp")

            # Save only after a complete successful download.
            df.to_csv(file_path, index=False)

            print(
                f"{city} {pollutant}: "
                f"{len(df)} valid records saved"
            )

        except Exception as exc:
            print(
                f"ERROR downloading {city} "
                f"{pollutant}: {exc}"
            )
            print("This pollutant can be retried later.")

print("\n=== ALL CITY DOWNLOAD FINISHED ===")

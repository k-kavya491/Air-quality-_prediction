
from datetime import datetime, timedelta, timezone
from pathlib import Path
import time

import pandas as pd

from ingestion.openaq_client import get_sensor_measurements

SENSORS = {
    "pm25": 12235460,
    "pm10": 12235459,
    "no2": 12235457,
    "o3": 12235458,
    "co": 12235455,
}

DAYS = 30
LIMIT = 1000

end = datetime.now(timezone.utc)
start = end - timedelta(days=DAYS)

output = Path("data/historical")
output.mkdir(parents=True, exist_ok=True)

print("=== VISAKHAPATNAM HISTORICAL DOWNLOAD ===")

for pollutant, sensor_id in SENSORS.items():
    # Preserve the already downloaded PM2.5 file.
    file_path = output / f"visakhapatnam_{pollutant}_raw.csv"

    if file_path.exists():
        print(f"\n{pollutant}: existing file found, skipping")
        continue

    rows = []
    current = start

    print(f"\nDownloading {pollutant}...")

    while current < end:
        next_day = min(current + timedelta(days=1), end)

        records = get_sensor_measurements(
            sensor_id,
            datetime_from=current.isoformat(),
            datetime_to=next_day.isoformat(),
            limit=LIMIT,
        )

        if len(records) >= LIMIT:
            raise RuntimeError(
                f"{pollutant}: daily API limit reached. "
                "Pagination is required."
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
        columns=["timestamp", pollutant, "unit", "sensor_id"]
    )

    if not df.empty:
        df["timestamp"] = pd.to_datetime(
            df["timestamp"],
            utc=True,
            errors="coerce",
        )

        df[pollutant] = pd.to_numeric(
            df[pollutant],
            errors="coerce",
        )

        df = df.dropna(subset=["timestamp", pollutant])
        df = df[df[pollutant] >= 0]
        df = df.drop_duplicates(
            subset=["timestamp", "sensor_id"]
        )
        df = df.sort_values("timestamp")

    df.to_csv(file_path, index=False)

    print(f"{pollutant}: {len(df)} valid records saved")
    print("File:", file_path)

print("\n=== DOWNLOAD FINISHED ===")

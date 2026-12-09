
from datetime import datetime, timedelta, timezone
import time

from ingestion.openaq_client import get_sensor_measurements

# Candidate PM2.5 sensors from station discovery.
SENSORS = {
    "hyderabad": 12235583,
    "delhi": 12234787,
    "mumbai": 12235926,
    "chennai": 12235653,
    "bengaluru": 12235361,
    "kolkata": 12235887,
}

end = datetime.now(timezone.utc)
start = end - timedelta(days=30)

print("=== ALL CITY HISTORICAL DATA CHECK ===")

for city, sensor_id in SENSORS.items():
    print(f"\nCity: {city}")
    print("PM2.5 Sensor ID:", sensor_id)

    try:
        records = get_sensor_measurements(
            sensor_id,
            datetime_from=start.isoformat(),
            datetime_to=end.isoformat(),
            limit=100
        )

        print("Records returned:", len(records))

        if records:
            first = records[0]
            parameter = first.get("parameter") or {}
            period = first.get("period") or {}

            print("Unit:", parameter.get("units"))
            print(
                "First timestamp:",
                (period.get("datetimeFrom") or {}).get("utc")
            )

    except Exception as exc:
        print("Error:", exc)

    time.sleep(0.5)

print("\n=== HISTORY CHECK FINISHED ===")

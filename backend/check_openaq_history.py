
from datetime import datetime, timedelta, timezone

from ingestion.openaq_client import get_sensor_measurements

SENSOR_ID =12235262
end = datetime.now(timezone.utc)
start = end - timedelta(days=30)

print("=== OPENAQ HISTORICAL DATA CHECK ===")
print("Sensor ID:", SENSOR_ID)
print("Start:", start.isoformat())
print("End:", end.isoformat())

try:
    records = get_sensor_measurements(
        SENSOR_ID,
        datetime_from=start.isoformat(),
        datetime_to=end.isoformat(),
        limit=100
    )

    print("\nRecords returned:", len(records))

    for record in records[:5]:
        print(record)

except Exception as exc:
    print("Historical data check failed:", exc)

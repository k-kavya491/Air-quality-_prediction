
from core.cities import CITIES
from ingestion.openaq_client import find_locations

city = CITIES["visakhapatnam"]
lat, lon = city["center"]

print("=== OPENAQ STATION DISCOVERY ===")
print("City:", city["label"])

try:
    stations = find_locations(
        lat,
        lon,
        radius_m=25000,
        limit=20
    )

    print("Stations returned:", len(stations))

    for station in stations:
        print("\nStation ID:", station.get("id"))
        print("Station name:", station.get("name"))

        coordinates = station.get("coordinates") or {}
        print("Coordinates:", coordinates)

        sensors = station.get("sensors") or []

        for sensor in sensors:
            parameter = sensor.get("parameter") or {}

            print(
                "Sensor:",
                sensor.get("id"),
                "|",
                parameter.get("name"),
                "|",
                parameter.get("units")
            )

except Exception as exc:
    print("OpenAQ discovery failed:", exc)

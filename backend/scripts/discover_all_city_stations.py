
from core.cities import CITIES
from ingestion.openaq_client import find_locations
import time

print("=== OPENAQ CITY STATION DISCOVERY ===")

for city_key, city in CITIES.items():
    if city_key == "visakhapatnam":
        continue

    lat, lon = city["center"]

    print(f"\n=== {city['label']} ===")

    try:
        stations = find_locations(
            lat,
            lon,
            radius_m=25000,
            limit=20
        )

        print("Stations found:", len(stations))

        for station in stations:
            sensors = station.get("sensors") or []

            pollutants = {}

            for sensor in sensors:
                parameter = sensor.get("parameter") or {}
                name = parameter.get("name")

                if name in {"pm25", "pm10", "no2", "o3", "co"}:
                    pollutants.setdefault(name, []).append({
                        "id": sensor.get("id"),
                        "unit": parameter.get("units")
                    })

            if pollutants:
                print("Station ID:", station.get("id"))
                print("Station:", station.get("name"))
                print("Sensors:", pollutants)

    except Exception as exc:
        print("Discovery failed:", exc)

    time.sleep(0.5)

print("\n=== DISCOVERY FINISHED ===")

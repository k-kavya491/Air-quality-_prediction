
from pathlib import Path
import time

import pandas as pd
import requests


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "historical"

CITIES = {
    "visakhapatnam": (17.6868, 83.2185),
    "hyderabad": (17.3850, 78.4867),
    "delhi": (28.6139, 77.2090),
    "mumbai": (19.0760, 72.8777),
    "chennai": (13.0827, 80.2707),
    "bengaluru": (12.9716, 77.5946),
    "kolkata": (22.5726, 88.3639),
}

API_URL = "https://archive-api.open-meteo.com/v1/archive"

WEATHER_VARIABLES = [
    "temperature_2m",
    "relative_humidity_2m",
    "surface_pressure",
    "wind_speed_10m",
    "precipitation",
]


def get_pollutant_date_range(city):
    path = DATA_DIR / f"{city}_hourly_pollutants.csv"

    if not path.exists():
        raise FileNotFoundError(
            f"Missing pollutant file: {path}"
        )

    df = pd.read_csv(path, usecols=["timestamp"])

    timestamps = pd.to_datetime(
        df["timestamp"],
        utc=True,
        errors="coerce",
    ).dropna()

    if timestamps.empty:
        raise ValueError(
            f"No valid timestamps for {city}"
        )

    return (
        timestamps.min().strftime("%Y-%m-%d"),
        timestamps.max().strftime("%Y-%m-%d"),
    )


def fetch_city_weather(city, lat, lon):
    start_date, end_date = get_pollutant_date_range(city)

    print(f"\nFetching {city.upper()}")
    print(f"Date range: {start_date} to {end_date}")

    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start_date,
        "end_date": end_date,
        "hourly": ",".join(WEATHER_VARIABLES),
        "timezone": "GMT",
    }

    response = requests.get(
        API_URL,
        params=params,
        timeout=60,
    )

    response.raise_for_status()
    payload = response.json()

    hourly = payload.get("hourly", {})

    if not hourly or "time" not in hourly:
        raise ValueError(
            f"No historical weather returned for {city}"
        )

    df = pd.DataFrame(hourly)

    df = df.rename(
        columns={
            "time": "timestamp",
            "temperature_2m": "temperature_c",
            "relative_humidity_2m": "humidity_percent",
            "surface_pressure": "pressure_hpa",
            "wind_speed_10m": "wind_speed_kmh",
            "precipitation": "precipitation_mm",
        }
    )

    df["timestamp"] = pd.to_datetime(
        df["timestamp"],
        utc=True,
    )

    df = df.sort_values("timestamp")

    output_path = (
        DATA_DIR / f"{city}_hourly_weather.csv"
    )

    df.to_csv(output_path, index=False)

    print(f"Saved {len(df)} hourly rows")
    print(f"File: {output_path}")


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    print("=== HISTORICAL WEATHER COLLECTION ===")

    for city, (lat, lon) in CITIES.items():
        try:
            fetch_city_weather(city, lat, lon)
        except (
            requests.RequestException,
            ValueError,
            FileNotFoundError,
        ) as error:
            print(f"FAILED {city}: {error}")

        time.sleep(1)

    print("\n=== WEATHER COLLECTION COMPLETE ===")


if __name__ == "__main__":
    main()

from ingestion import weather_client, traffic_client
from ingestion.errors import ExternalAPIError
from services import air_quality
from services.environment_cleaning import clean_environmental_data
from services.environmental_aggregator import aggregate_environmental_data
from db.environmental_storage import store_environmental_reading
import time
from concurrent.futures import ThreadPoolExecutor


class NoEnvironmentalData(Exception):
    pass


_cache = {}
CACHE_SECONDS = 300


def get_current_environmental_data(lat: float, lon: float) -> dict:
    key = (round(float(lat), 4), round(float(lon), 4))
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]

    warnings = []
    aq_data = weather_data = traffic_data = None

    def fetch_air_quality():
        try:
            return "air_quality", air_quality.get_current_air_quality(lat, lon), None
        except air_quality.NoAirQualityData as exc:
            return "air_quality", None, f"Air quality: {exc}"
        except Exception:
            return "air_quality", None, "Air quality provider failed"

    def fetch_weather():
        try:
            return "weather", weather_client.fetch_weather(lat, lon), None
        except ExternalAPIError as exc:
            return "weather", None, f"Weather: {exc}"

    def fetch_traffic():
        try:
            return "traffic", traffic_client.fetch_traffic(lat, lon), None
        except ExternalAPIError as exc:
            return "traffic", None, f"Traffic: {exc}"

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = pool.map(
            lambda fn: fn(),
            (fetch_air_quality, fetch_weather, fetch_traffic),
        )
        for kind, data, warning in results:
            if kind == "air_quality":
                aq_data = data
            elif kind == "weather":
                weather_data = data
            else:
                traffic_data = data
            if warning:
                warnings.append(warning)

    if aq_data is None and weather_data is None and traffic_data is None:
        raise NoEnvironmentalData("No environmental providers returned data")

    combined = aggregate_environmental_data(
        lat, lon, aq_data, weather_data, traffic_data, warnings
    )
    cleaned, cleaning_warnings = clean_environmental_data(combined)
    cleaned["warnings"].extend(cleaning_warnings)

    try:
        store_environmental_reading(cleaned)
        cleaned["storage"] = {"stored": True, "database": "influxdb"}
    except Exception:
        cleaned["storage"] = {
            "stored": False,
            "database": "influxdb",
            "warning": "Historical storage is unavailable; live data is still returned",
        }
        cleaned["warnings"].append("InfluxDB write failed; live response was not discarded")

    _cache[key] = (time.time(), cleaned)
    return cleaned

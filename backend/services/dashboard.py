import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import datetime, timedelta, timezone
import pandas as pd

from core.cities import CITIES
from ingestion import waqi_client, openaq_client
from ingestion.errors import ExternalAPIError
from services import pollutants

CACHE_SECONDS = 600  # 10 minutes, to respect WAQI limits
ALERT_THRESHOLD = 150
SEVERE_THRESHOLD = 200
CATEGORY_ORDER = [
    "Good",
    "Moderate",
    "Unhealthy for Sensitive Groups",
    "Unhealthy",
    "Very Unhealthy",
    "Hazardous",
]
_cache = {}


class NoDashboardData(Exception):
    pass


def _parse_station(item, now):
    """Return a clean station, or None if it has no current reading."""
    aqi = pollutants.to_int(item.get("aqi"))  # "-" means no reading
    if aqi is None or not 0 <= aqi <= 1000:
        return None

    station = item.get("station") or {}
    t = item.get("time") or {}
    if station.get("time"):
        ts = pollutants.parse_timestamp(s=station["time"])
    else:
        ts = pollutants.parse_timestamp(s=t.get("stime"), tz=t.get("tz"))
    if ts is None or ts > now + timedelta(hours=1) or now - ts > pollutants.MAX_AGE:
        return None

    lat, lon = item.get("lat"), item.get("lon")
    geo = station.get("geo") or []
    if (lat is None or lon is None) and len(geo) == 2:
        lat, lon = geo
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        lat = lon = None

    return {
        "uid": str(item.get("uid")),
        "name": station.get("name") or f"Station {item.get('uid')}",
        "aqi": aqi,
        "category": pollutants.aqi_category(aqi),
        "latitude": lat,
        "longitude": lon,
        "last_updated": ts,
    }


def _fetch_full_station(item, city, now):
    """Retrieve a station's full feed when the bounds response only has '-' AQI."""
    uid = item.get("uid")
    if uid is None:
        return None

    try:
        data = waqi_client.fetch_station_feed(uid)
    except ExternalAPIError:
        return None

    parsed = pollutants.normalize_waqi(
        data,
        city["center"][0],
        city["center"][1],
        now,
    )
    aqi = parsed["aqi"]
    station = parsed["station"]
    if not aqi or not station:
        return None

    distance = station.get("distance_km")
    if distance is not None and distance > pollutants.FAR_STATION_KM:
        return None

    return {
        "uid": str(uid),
        "name": station["name"],
        "aqi": aqi["value"],
        "category": aqi["category"],
        "latitude": station["latitude"],
        "longitude": station["longitude"],
        "last_updated": station["last_updated"],
    }


def _nearest_live_station(city, now):
    """When no city stations report, use the live station nearest the city centre."""
    lat, lon = city["center"]
    try:
        data = waqi_client.fetch_geo_feed(lat, lon)
    except ExternalAPIError:
        return None

    parsed = pollutants.normalize_waqi(data, lat, lon, now)
    aqi, st = parsed["aqi"], parsed["station"]
    if not aqi or not st:
        return None

    distance = st.get("distance_km")
    where = f"{distance} km away" if distance is not None else "distance unknown"
    return {
        "station": {
            "uid": st["id"],
            "name": aqi["station"],
            "aqi": aqi["value"],
            "category": aqi["category"],
            "latitude": st["latitude"],
            "longitude": st["longitude"],
            "last_updated": aqi["timestamp"],
        },
        "warning": (
            f"No stations in {city['label']} are reporting right now, so the nearest "
            f"live station is shown ({aqi['station']}, {where})"
        ),
    }


def _collect_openaq_stations(city, now):
    lat, lon = city["center"]
    try:
        locations = openaq_client.find_locations(lat, lon, radius_m=25000, limit=6)
    except ExternalAPIError:
        return [], "No additional OpenAQ stations were available"

    stations = []
    ignored = 0
    for location in locations:
        location_id = location.get("id")
        if location_id is None:
            continue
        try:
            sensors = location.get("sensors") or openaq_client.get_location_sensors(location_id)
            latest = openaq_client.get_latest(location_id)
        except ExternalAPIError:
            continue

        sensor_map = {}
        for sensor in sensors:
            parameter = sensor.get("parameter") or {}
            if sensor.get("id") is not None and parameter.get("name"):
                sensor_map[sensor["id"]] = {
                    "name": parameter["name"],
                    "units": parameter.get("units"),
                }

        station, dropped = pollutants.normalize_openaq_station(
            location, sensor_map, latest, lat, lon, now
        )
        ignored += dropped
        if not station:
            continue

        estimated = pollutants.estimate_aqi(
            pollutants.summarize_pollutants([station])
        )
        if estimated is None:
            continue

        stations.append({
            "uid": f"openaq-{station['id']}",
            "name": station["name"],
            "aqi": estimated["value"],
            "category": estimated["category"],
            "latitude": station["latitude"],
            "longitude": station["longitude"],
            "last_updated": station["last_updated"],
        })

    warning = "OpenAQ stations added with calculated AQI from PM2.5/PM10"
    if ignored:
        warning += f"; {ignored} readings were ignored"
    return stations, warning


def _historical_station(city_key, city):
    """Fast last-known fallback used only when live providers have no local station."""
    try:
        # Prefer recent live InfluxDB readings over the processed historical CSV.
        from services.forecast_service import _query_city_readings, _pivot_and_convert
        raw = _query_city_readings(city_key)
        if not raw.empty:
            hourly = _pivot_and_convert(raw).sort_values("hour")
            hourly = hourly.dropna(subset=["aqi_extended_estimate"])
            if not hourly.empty:
                row = hourly.iloc[-1]
                aqi = pollutants.to_int(row["aqi_extended_estimate"])
                ts = row["hour"]
                if aqi is not None:
                    return {
                        "station": {
                            "uid": f"{city_key}-influx-live",
                            "name": f"{city['label']} · Latest monitored AQI",
                            "aqi": aqi,
                            "category": pollutants.aqi_category(aqi),
                            "latitude": city["center"][0],
                            "longitude": city["center"][1],
                            "last_updated": ts,
                        },
                        "warning": "No local live stations were found; showing the latest monitored AQI from AirSense.",
                    }
    except Exception:
        pass

    base = Path(__file__).resolve().parent.parent
    csv_path = base / "data" / "processed" / f"{city_key}_model_dataset.csv"
    if not csv_path.exists():
        return None

    try:
        df = pd.read_csv(csv_path)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
        df = df.dropna(subset=["timestamp", "aqi_extended_estimate"])
        df = df.sort_values("timestamp")
        if df.empty:
            return None
        row = df.iloc[-1]
        aqi = pollutants.to_int(row["aqi_extended_estimate"])
        if aqi is None:
            return None
        return {
            "station": {
                "uid": f"{city_key}-historical-estimate",
                "name": f"{city['label']} · Historical AQI estimate",
                "aqi": aqi,
                "category": pollutants.aqi_category(aqi),
                "latitude": city["center"][0],
                "longitude": city["center"][1],
                "last_updated": row["timestamp"],
            },
            "warning": (
                "No local live stations were found; showing the latest available "
                "historical AQI estimate, not a live station reading."
            ),
        }
    except Exception:
        return None


def get_overview(city_key):
    hit = _cache.get(city_key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]

    city = CITIES[city_key]
    warnings = []

    raw = waqi_client.fetch_bounds(city["bounds"])
    if not raw:
        warnings.append("No stations found in the city area, so a name search was used")
        raw = waqi_client.search_stations(city["keyword"])

    now = datetime.now(timezone.utc)
    seen, stations, skipped = set(), [], 0
    candidates = []
    for item in raw:
        uid = item.get("uid")
        if uid in seen:
            continue
        seen.add(uid)
        parsed = _parse_station(item, now)
        if parsed:
            stations.append(parsed)
        else:
            candidates.append(item)

    # Bounds/map results often contain station names but "-" for AQI. Fetch the
    # full feed concurrently to recover the real station reading.
    if candidates:
        with ThreadPoolExecutor(max_workers=6) as executor:
            enriched = list(executor.map(
                lambda item: _fetch_full_station(item, city, now),
                candidates[:20],
            ))
        recovered = [station for station in enriched if station is not None]
        stations.extend(recovered)
        skipped += max(len(candidates) - len(recovered), 0)

    if skipped:
        warnings.append(
            f"{skipped} stations were ignored (no current reading or older than 24 hours)"
        )

    openaq_stations, openaq_warning = _collect_openaq_stations(city, now)
    seen_uids = {station["uid"] for station in stations}
    for station in openaq_stations:
        if station["uid"] not in seen_uids:
            stations.append(station)
            seen_uids.add(station["uid"])
    if openaq_stations:
        warnings.append(openaq_warning)

    is_fallback = False

    if not stations:
        fallback = _nearest_live_station(city, now)
        if fallback is None:
            fallback = _historical_station(city_key, city)
        if fallback is None:
            raise NoDashboardData(
                f"No current air quality readings or fallback data found for {city['label']} "
                f"({len(seen)} stations found)"
            )
        stations = [fallback["station"]]
        is_fallback = True
        warnings.append(fallback["warning"])

    stations.sort(key=lambda s: s["aqi"], reverse=True)
    aqis = [s["aqi"] for s in stations]
    avg = round(sum(aqis) / len(aqis))

    counts = {name: 0 for name in CATEGORY_ORDER}
    for s in stations:
        counts[s["category"]] += 1

    result = {
        "city": city_key,
        "city_label": city["label"],
        "stats": {
            "active_stations": len(stations),
            "alerts_now": sum(1 for a in aqis if a > ALERT_THRESHOLD),
            "severe_now": sum(1 for a in aqis if a > SEVERE_THRESHOLD),
            "alert_threshold": ALERT_THRESHOLD,
            "avg_aqi": avg,
            "avg_category": pollutants.aqi_category(avg),
        },
        "stations": stations,
        "category_breakdown": [
            {"category": name, "count": counts[name]} for name in CATEGORY_ORDER
        ],
        "warnings": warnings,
                "is_fallback": is_fallback,
        "updated_at": now,
    }
    _cache[city_key] = (time.time(), result)
    return result
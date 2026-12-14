from datetime import datetime, timezone

import requests

from core.config import settings
from ingestion.errors import ExternalAPIError


TRAFFIC_FLOW_URL = (
    "https://api.tomtom.com/traffic/services/4/flowSegmentData/relative0/10/json"
)
_traffic_cache: dict[tuple[float, float], dict] = {}


def fetch_traffic(lat: float, lon: float) -> dict:
    """Fetch traffic flow for the road segment nearest the supplied coordinates."""
    cache_key = (round(float(lat), 4), round(float(lon), 4))

    if not settings.TOMTOM_API_KEY:
        raise ExternalAPIError("TomTom API key is missing")

    offsets = (
        (0.0, 0.0),
        (0.005, 0.0),
        (-0.005, 0.0),
        (0.0, 0.005),
        (0.0, -0.005),
    )
    payload = None
    last_status = None

    try:
        for lat_offset, lon_offset in offsets:
            response = requests.get(
                TRAFFIC_FLOW_URL,
                params={
                    "point": f"{float(lat) + lat_offset},{float(lon) + lon_offset}",
                    "key": settings.TOMTOM_API_KEY,
                    "unit": "KMPH",
                },
                timeout=8,
            )

            last_status = response.status_code
            if response.status_code == 401 or response.status_code == 403:
                raise ExternalAPIError(
                    "TomTom rejected the API key or the key lacks Traffic API access"
                )
            if response.status_code == 429:
                raise ExternalAPIError("TomTom Traffic API rate limit reached")
            if response.status_code >= 400:
                continue

            candidate = response.json()
            if candidate.get("flowSegmentData"):
                payload = candidate
                break
    except ExternalAPIError:
        if cache_key in _traffic_cache:
            fallback = dict(_traffic_cache[cache_key])
            fallback["stale"] = True
            fallback["note"] = "Recent cached traffic data used because TomTom is temporarily unavailable"
            return fallback
        raise
    except (requests.RequestException, ValueError):
        if cache_key in _traffic_cache:
            fallback = dict(_traffic_cache[cache_key])
            fallback["stale"] = True
            fallback["note"] = "Recent cached traffic data used because TomTom is temporarily unavailable"
            return fallback
        raise ExternalAPIError(
            "TomTom Traffic API is unreachable or returned invalid data"
        )

    if payload is None:
        if cache_key in _traffic_cache:
            fallback = dict(_traffic_cache[cache_key])
            fallback["stale"] = True
            fallback["note"] = "Recent cached traffic data used because TomTom is temporarily unavailable"
            return fallback
        raise ExternalAPIError(
            f"TomTom returned no usable traffic flow data (HTTP {last_status or 'unknown'})"
        )

    segment = payload.get("flowSegmentData") or {}
    if not segment:
        if cache_key in _traffic_cache:
            fallback = dict(_traffic_cache[cache_key])
            fallback["stale"] = True
            fallback["note"] = "Recent cached traffic data used because TomTom is temporarily unavailable"
            return fallback
        raise ExternalAPIError(
            "TomTom returned no traffic flow data for this location"
        )

    result = {
        "current_speed_kmh": segment.get("currentSpeed"),
        "free_flow_speed_kmh": segment.get("freeFlowSpeed"),
        "current_travel_time_seconds": segment.get("currentTravelTime"),
        "free_flow_travel_time_seconds": segment.get("freeFlowTravelTime"),
        "confidence": segment.get("confidence"),
        "road_closed": segment.get("roadClosure"),
        "functional_road_class": segment.get("frc"),
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "source": "tomtom",
        "stale": False,
        "note": "Live TomTom traffic flow",
    }
    _traffic_cache[cache_key] = dict(result)
    return result

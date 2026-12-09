"""
TomTom Routing API client.

Fetches road routes between two coordinates, including:
  - Decoded polyline waypoints (lat/lon list)
  - Total distance in metres
  - Total travel time in seconds
  - Up to MAX_ALTERNATIVES alternative routes

TomTom Routing API v1 docs:
  https://developer.tomtom.com/routing-api/documentation/routing/calculate-route
"""

import polyline as polyline_lib

from core.config import settings
from ingestion.errors import ExternalAPIError
from ingestion.http import get_json

ROUTING_URL = (
    "https://api.tomtom.com/routing/1/calculateRoute"
    "/{origin}:{destination}/json"
)

MAX_ALTERNATIVES = 2          # up to 2 extra routes beside the primary
MIN_WAYPOINTS = 2             # minimum points to constitute a valid route


def fetch_routes(
    from_lat: float,
    from_lon: float,
    to_lat: float,
    to_lon: float,
) -> list[dict]:
    """
    Return a list of route dicts (1 primary + up to MAX_ALTERNATIVES).
    Each dict has:
        label          str   "Route 1", "Route 2", …
        distance_m     int   total road distance in metres
        duration_s     int   estimated travel time in seconds
        waypoints      list  [{lat, lon}, …] decoded from the route geometry
    Raises ExternalAPIError on API failure or missing key.
    """
    if not settings.TOMTOM_API_KEY:
        raise ExternalAPIError("TomTom API key is missing")

    origin = f"{from_lat},{from_lon}"
    destination = f"{to_lat},{to_lon}"
    url = ROUTING_URL.format(origin=origin, destination=destination)

    data = get_json(
        "TomTom Routing",
        url,
        params={
            "key": settings.TOMTOM_API_KEY,
            "maxAlternatives": MAX_ALTERNATIVES,
            "routeRepresentation": "polyline",
            "computeBestOrder": "false",
            "routeType": "fastest",
            "travelMode": "car",
        },
        bad_request_message="TomTom Routing: invalid coordinates or unsupported route",
    )

    raw_routes = data.get("routes") or []
    if not raw_routes:
        raise ExternalAPIError("TomTom Routing returned no routes for this journey")

    routes = []
    for idx, raw in enumerate(raw_routes[:MAX_ALTERNATIVES + 1]):
        summary = raw.get("summary") or {}
        legs = raw.get("legs") or []
        geometry = raw.get("guidance") or {}

        # Collect all points from all legs
        points: list[dict] = []
        for leg in legs:
            for pt in leg.get("points") or []:
                try:
                    points.append({
                        "lat": float(pt["latitude"]),
                        "lon": float(pt["longitude"]),
                    })
                except (KeyError, TypeError, ValueError):
                    continue

        # Fallback: decode encoded polyline if present
        if len(points) < MIN_WAYPOINTS:
            encoded = raw.get("overview_polyline", {}).get("points", "")
            if encoded:
                try:
                    decoded = polyline_lib.decode(encoded)
                    points = [{"lat": lat, "lon": lon} for lat, lon in decoded]
                except Exception:
                    pass

        # Last fallback: just use origin + destination
        if len(points) < MIN_WAYPOINTS:
            points = [
                {"lat": from_lat, "lon": from_lon},
                {"lat": to_lat, "lon": to_lon},
            ]

        distance_m = summary.get("lengthInMeters") or 0
        duration_s = summary.get("travelTimeInSeconds") or 0

        routes.append({
            "label": f"Route {idx + 1}",
            "distance_m": int(distance_m),
            "duration_s": int(duration_s),
            "waypoints": points,
        })

    return routes

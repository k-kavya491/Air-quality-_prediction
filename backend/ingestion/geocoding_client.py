"""
Geocoding client — converts place names to lat/lon coordinates.

Primary:  OpenStreetMap Nominatim (free, no API key required)
Fallback: Google Geocoding API (requires GOOGLE_MAPS_KEY in .env)

Nominatim usage policy: 1 request/second max, User-Agent required.
"""

from core.config import settings
from ingestion.errors import ExternalAPIError
from ingestion.http import get_json

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
GOOGLE_GEOCODING_URL = "https://maps.googleapis.com/maps/api/geocode/json"
_USER_AGENT = "AirSense/1.0 (pollution-aware routing)"


def geocode(place_name: str) -> dict:
    """
    Return {lat, lon, formatted_address} for a given place name.
    Tries Nominatim first; falls back to Google if a key is available.
    Raises ExternalAPIError if the place cannot be found.
    """
    place_name = place_name.strip()
    if not place_name:
        raise ExternalAPIError("Place name cannot be empty")

    # ── Try Nominatim (OpenStreetMap) ──────────────────────────────────────
    try:
        data = get_json(
            "Nominatim",
            NOMINATIM_URL,
            params={
                "q": place_name,
                "format": "json",
                "limit": 1,
                "addressdetails": 0,
            },
            headers={"User-Agent": _USER_AGENT},
            timeout=10,
        )

        if data and isinstance(data, list) and len(data) > 0:
            hit = data[0]
            return {
                "lat": float(hit["lat"]),
                "lon": float(hit["lon"]),
                "formatted_address": hit.get("display_name", place_name),
            }
    except ExternalAPIError:
        pass  # fall through to Google

    # ── Fallback: Google Geocoding ─────────────────────────────────────────
    if settings.GOOGLE_MAPS_KEY:
        try:
            gdata = get_json(
                "Google Geocoding",
                GOOGLE_GEOCODING_URL,
                params={"address": place_name, "key": settings.GOOGLE_MAPS_KEY},
                timeout=10,
            )
            if gdata.get("status") == "OK":
                result = gdata["results"][0]
                loc = result["geometry"]["location"]
                return {
                    "lat": float(loc["lat"]),
                    "lon": float(loc["lng"]),
                    "formatted_address": result.get("formatted_address", place_name),
                }
        except ExternalAPIError:
            pass

    raise ExternalAPIError(
        f"Could not find location: '{place_name}'. "
        "Try a more specific name, e.g. 'Visakhapatnam Airport, India'."
    )

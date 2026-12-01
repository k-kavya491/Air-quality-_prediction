"""
Route Pollution Estimation API.

POST /api/route/pollution-estimate
    Given source and destination (coordinates or place names), fetches road
    routes from TomTom, estimates AQI at sample points along each route using
    IDW interpolation, computes total pollution exposure, and returns a
    ranked comparison.

GET /api/route/geocode?place=...
    Converts a place name to coordinates via Google Geocoding API.
"""

from fastapi import APIRouter, HTTPException, Query

from ingestion.errors import ExternalAPIError
from ingestion import geocoding_client
from ingestion.routing_client import fetch_routes
from schemas.route import RouteRequest, RouteResponse, GeocodeResponse
from services.route_pollution import compare_routes

router = APIRouter(prefix="/route", tags=["route pollution"])


@router.get("/geocode", response_model=GeocodeResponse)
def geocode_place(place: str = Query(..., min_length=1, description="Place name to geocode")):
    """
    Convert a place name (e.g., "Visakhapatnam Airport") to coordinates.
    Uses Google Geocoding API.
    """
    try:
        result = geocoding_client.geocode(place)
        return GeocodeResponse(
            lat=result["lat"],
            lon=result["lon"],
            formatted_address=result["formatted_address"],
        )
    except ExternalAPIError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/pollution-estimate", response_model=RouteResponse)
def estimate_route_pollution(body: RouteRequest):
    """
    Estimate pollution exposure for road routes between two locations.

    You can provide either:
    - Coordinates: `from_lat`, `from_lon`, `to_lat`, `to_lon`
    - Place names: `from_place`, `to_place`

    The endpoint will geocode place names automatically.

    - Fetches up to 3 alternative routes from TomTom Routing API.
    - Divides each route into 10 segments.
    - Estimates AQI at each segment midpoint via IDW interpolation.
    - Calculates total exposure = Σ(AQI × time_hours) per route.
    - Returns all routes ranked by exposure, lowest first.
    """
    # Geocode origin if needed
    if body.from_lat is None or body.from_lon is None:
        try:
            origin = geocoding_client.geocode(body.from_place)
            from_lat, from_lon = origin["lat"], origin["lon"]
            from_label = body.from_label or origin["formatted_address"]
        except ExternalAPIError as exc:
            raise HTTPException(status_code=422, detail=f"Could not geocode origin: {exc}") from exc
    else:
        from_lat, from_lon = body.from_lat, body.from_lon
        from_label = body.from_label

    # Geocode destination if needed
    if body.to_lat is None or body.to_lon is None:
        try:
            destination = geocoding_client.geocode(body.to_place)
            to_lat, to_lon = destination["lat"], destination["lon"]
            to_label = body.to_label or destination["formatted_address"]
        except ExternalAPIError as exc:
            raise HTTPException(status_code=422, detail=f"Could not geocode destination: {exc}") from exc
    else:
        to_lat, to_lon = body.to_lat, body.to_lon
        to_label = body.to_label

    # Validate that origin and destination differ
    if abs(from_lat - to_lat) < 1e-5 and abs(from_lon - to_lon) < 1e-5:
        raise HTTPException(
            status_code=422,
            detail="Origin and destination are the same location",
        )

    # Fetch road routes
    try:
        routes = fetch_routes(from_lat, from_lon, to_lat, to_lon)
    except ExternalAPIError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if not routes:
        raise HTTPException(
            status_code=404,
            detail="No routes found between the given coordinates",
        )

    # Analyse and compare routes
    try:
        result = compare_routes(routes)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Route pollution analysis failed: {exc}",
        ) from exc

    return RouteResponse(
        from_lat=from_lat,
        from_lon=from_lon,
        to_lat=to_lat,
        to_lon=to_lon,
        from_label=from_label,
        to_label=to_label,
        routes=result["routes"],
        comparison=result["comparison"],
        recommended_label=result["recommended_label"],
        recommended_reason=result["recommended_reason"],
    )

"""
Spatial interpolation API endpoints.

GET /api/air-quality/interpolated
    Estimate AQI at an arbitrary lat/lon using IDW or Kriging.
    Fetches live station data from WAQI + OpenAQ, runs the selected
    interpolation algorithm, and returns the estimate.

GET /api/air-quality/compare-methods
    Run both IDW and Kriging at the same point and compare results.
    Optionally accepts a known reference AQI to compute absolute errors.

GET /api/air-quality/heatmap/{city}
    Build an interpolated AQI grid over a city's bounding box.
    Returns a JSON grid of (lat, lon, aqi) points for frontend rendering.
"""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from core.cities import CITIES
from ingestion.errors import ExternalAPIError
from schemas.interpolation import (
    ComparisonResponse,
    HeatmapResponse,
    HeatmapPoint,
    InterpolatedAQIResponse,
    MethodResult,
    StationPoint,
)
from services import air_quality as aq_service
from services.interpolation import (
    MAX_COVERAGE_KM,
    MIN_COVERED_STATIONS,
    build_heatmap_grid,
    build_station_readings,
    compare_methods,
    idw_estimate,
    kriging_estimate,
)
from services.pollutants import aqi_category

router = APIRouter(prefix="/air-quality", tags=["spatial interpolation"])

# Grid resolution for heatmaps
HEATMAP_ROWS = 10
HEATMAP_COLS = 10


def _fetch_stations(lat: float, lon: float) -> tuple[list, list[str]]:
    """
    Fetch live station data from WAQI + OpenAQ.
    Returns (stations_list, warnings).  Raises HTTPException on hard failures.
    """
    try:
        result = aq_service.get_current_air_quality(lat, lon)
    except aq_service.NoAirQualityData as exc:
        raise HTTPException(
            status_code=503 if exc.unavailable else 404,
            detail=str(exc),
        ) from exc
    except ExternalAPIError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    # Attach the top-level AQI value onto each station so build_station_readings
    # can use value_key="aqi".
    stations = result.get("stations", [])
    aqi_info = result.get("aqi")
    for st in stations:
        if "aqi_value" not in st and aqi_info:
            st["aqi_value"] = aqi_info.get("value")

    return stations, result.get("warnings", [])


def _to_station_points(readings) -> list[StationPoint]:
    return [
        StationPoint(
            station_id=r.station_id,
            station_name=r.station_name,
            latitude=r.latitude,
            longitude=r.longitude,
            distance_km=r.distance_km,
            value=r.value,
            source=r.source,
        )
        for r in readings
    ]


def _to_method_result(result) -> MethodResult:
    return MethodResult(
        method=result.method,
        estimated_value=result.estimated_value,
        variance=result.variance,
        stations_used=result.stations_used,
        nearest_station_km=result.nearest_station_km,
        is_covered=result.is_covered,
        warning=result.warning,
    )


# ── 1. Single-point interpolated AQI ──────────────────────────────────────

@router.get("/interpolated", response_model=InterpolatedAQIResponse)
def get_interpolated_aqi(
    lat: float = Query(..., ge=-90, le=90, allow_inf_nan=False,
                       description="Query latitude"),
    lon: float = Query(..., ge=-180, le=180, allow_inf_nan=False,
                       description="Query longitude"),
    method: str = Query("idw", pattern="^(idw|kriging)$",
                        description="Interpolation algorithm: idw or kriging"),
):
    """
    Estimate AQI at the given coordinates using IDW or Kriging.

    Station data is fetched live from WAQI and OpenAQ.  The selected
    algorithm is applied to the available readings.  A warning is
    returned when station coverage is insufficient.
    """
    if lat == 0 and lon == 0:
        raise HTTPException(status_code=422, detail="Coordinates 0,0 are not valid")

    stations, _warnings = _fetch_stations(lat, lon)
    readings = build_station_readings(stations, lat, lon, value_key="aqi")

    if method == "kriging":
        result = kriging_estimate(readings, lat, lon)
    else:
        result = idw_estimate(readings)

    category = aqi_category(int(result.estimated_value)) if result.estimated_value is not None else None

    combined_warning = result.warning
    if _warnings:
        extra = "; ".join(_warnings)
        combined_warning = f"{combined_warning}; {extra}" if combined_warning else extra

    return InterpolatedAQIResponse(
        latitude=lat,
        longitude=lon,
        method=result.method,
        estimated_aqi=result.estimated_value,
        aqi_category=category,
        variance=result.variance,
        stations_used=result.stations_used,
        nearest_station_km=result.nearest_station_km,
        is_covered=result.is_covered,
        stations=_to_station_points(readings),
        warning=combined_warning,
    )


# ── 2. Method comparison ───────────────────────────────────────────────────

@router.get("/compare-methods", response_model=ComparisonResponse)
def compare_interpolation_methods(
    lat: float = Query(..., ge=-90, le=90, allow_inf_nan=False),
    lon: float = Query(..., ge=-180, le=180, allow_inf_nan=False),
    reference_aqi: Optional[float] = Query(
        None, ge=0, le=500,
        description="Known AQI at this point (for error calculation)",
    ),
):
    """
    Run IDW and Kriging at the same location and compare their estimates.

    If ``reference_aqi`` is supplied (e.g. from a known ground-truth
    station), absolute errors are reported and the better-performing
    method is identified.
    """
    if lat == 0 and lon == 0:
        raise HTTPException(status_code=422, detail="Coordinates 0,0 are not valid")

    stations, _warnings = _fetch_stations(lat, lon)
    readings = build_station_readings(stations, lat, lon, value_key="aqi")

    comp = compare_methods(readings, lat, lon, reference_value=reference_aqi)

    # Determine which method performed better
    better: Optional[str] = None
    if comp.idw_error is not None and comp.kriging_error is not None:
        if comp.idw_error < comp.kriging_error:
            better = "idw"
        elif comp.kriging_error < comp.idw_error:
            better = "kriging"
        else:
            better = "tie"

    return ComparisonResponse(
        latitude=lat,
        longitude=lon,
        reference_aqi=reference_aqi,
        idw=_to_method_result(comp.idw),
        kriging=_to_method_result(comp.kriging),
        idw_error=comp.idw_error,
        kriging_error=comp.kriging_error,
        better_method=better,
        stations=_to_station_points(readings),
    )


# ── 3. City heatmap grid ───────────────────────────────────────────────────

@router.get("/heatmap/{city_key}", response_model=HeatmapResponse)
def get_city_heatmap(
    city_key: str,
    method: str = Query("idw", pattern="^(idw|kriging)$",
                        description="Interpolation algorithm for the grid"),
):
    """
    Build an interpolated AQI grid over a city's bounding box.

    Station data is fetched once from the city centre, then IDW or
    Kriging is applied to each grid point.  Returns a
    ``{rows × cols}`` grid of (lat, lon, aqi, is_covered) values.
    """
    city_key = city_key.lower()
    if city_key not in CITIES:
        raise HTTPException(status_code=404, detail="City not supported")

    city = CITIES[city_key]
    center_lat, center_lon = city["center"]

    # Parse bounding box string "lat_min,lon_min,lat_max,lon_max"
    try:
        parts = [float(x) for x in city["bounds"].split(",")]
        lat_min, lon_min, lat_max, lon_max = parts
    except (ValueError, KeyError):
        raise HTTPException(status_code=500, detail="Invalid city bounds configuration")

    stations, _warnings = _fetch_stations(center_lat, center_lon)
    readings = build_station_readings(stations, center_lat, center_lon, value_key="aqi")

    if not readings:
        raise HTTPException(
            status_code=503,
            detail=f"No station data available for {city['label']}",
        )

    grid_dicts = build_heatmap_grid(
        readings,
        bounds=(lat_min, lon_min, lat_max, lon_max),
        n_lat=HEATMAP_ROWS,
        n_lon=HEATMAP_COLS,
        method=method,
    )

    grid_points = [
        HeatmapPoint(
            lat=p["lat"],
            lon=p["lon"],
            aqi=p["aqi"],
            is_covered=p["is_covered"],
        )
        for p in grid_dicts
    ]

    warning: Optional[str] = None
    uncovered = sum(1 for p in grid_points if not p.is_covered)
    if uncovered > 0:
        warning = (
            f"{uncovered} of {len(grid_points)} grid points have fewer than "
            f"{MIN_COVERED_STATIONS} stations within {MAX_COVERAGE_KM} km and may be unreliable."
        )

    return HeatmapResponse(
        city=city_key,
        method=method,
        grid_rows=HEATMAP_ROWS,
        grid_cols=HEATMAP_COLS,
        stations_used=len(readings),
        grid=grid_points,
        warning=warning,
    )




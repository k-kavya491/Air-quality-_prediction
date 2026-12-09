"""
Spatial interpolation service — IDW and Kriging AQI estimation.

Both algorithms estimate AQI (or a pollutant concentration) at an
arbitrary query point using readings from nearby monitoring stations.

IDW (Inverse Distance Weighting)
─────────────────────────────────
  value = Σ(wᵢ · vᵢ) / Σ(wᵢ)   where wᵢ = 1 / dᵢᵖ

  Power p=2 is standard. A station within MIN_DISTANCE_KM is treated as
  an exact observation (its value is returned directly).

Kriging
───────
  Ordinary Kriging via PyKrige. Uses an exponential variogram fitted to
  whatever stations are available. Falls back to IDW when fewer than
  MIN_KRIGING_STATIONS stations are present (Kriging needs at least 3
  non-collinear points for a meaningful variogram fit).

Coverage
────────
  A query is considered "covered" when at least MIN_COVERED_STATIONS
  stations lie within MAX_COVERAGE_KM km.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

logger = logging.getLogger(__name__)

# ── Configuration ──────────────────────────────────────────────────────────
IDW_POWER = 2.0          # IDW distance exponent
MIN_DISTANCE_KM = 0.05   # treat as exact match if closer than this
MAX_IDW_RADIUS_KM = 100  # ignore stations beyond this radius
MAX_COVERAGE_KM = 50     # coverage radius for the "sufficient data" check
MIN_COVERED_STATIONS = 2 # stations needed inside MAX_COVERAGE_KM for "covered"
MIN_KRIGING_STATIONS = 3 # minimum stations for Kriging to be meaningful


# ── Data types ─────────────────────────────────────────────────────────────

@dataclass
class StationReading:
    """One station with its coordinates and a numeric value to interpolate."""
    station_id: str
    station_name: str
    latitude: float
    longitude: float
    distance_km: float          # pre-computed from query point
    value: float                # AQI or concentration
    source: str = "unknown"


@dataclass
class InterpolationResult:
    """Result of one interpolation method at a single query point."""
    method: str                             # "idw" | "kriging"
    estimated_value: Optional[float]        # None if estimation failed
    variance: Optional[float] = None        # Kriging variance (σ²); None for IDW
    stations_used: int = 0
    nearest_station_km: Optional[float] = None
    is_covered: bool = False
    warning: Optional[str] = None


@dataclass
class ComparisonResult:
    """IDW and Kriging results side-by-side with error metrics."""
    idw: InterpolationResult
    kriging: InterpolationResult
    reference_value: Optional[float] = None   # known value at query point (for validation)
    idw_error: Optional[float] = None         # |idw - reference|
    kriging_error: Optional[float] = None     # |kriging - reference|
    stations: list = field(default_factory=list)  # StationReading list


# ── Distance helper ────────────────────────────────────────────────────────

def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = (math.sin(dp / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2)
    return 2 * r * math.asin(math.sqrt(max(0.0, a)))


# ── Station preparation ────────────────────────────────────────────────────

def build_station_readings(
    stations: list[dict],
    query_lat: float,
    query_lon: float,
    value_key: str = "aqi",
) -> list[StationReading]:
    """
    Convert raw station dicts (as returned by services.air_quality) into
    StationReading objects.  ``value_key`` selects which field to use:
      - "aqi"   → station["aqi_value"] (a pre-extracted int/float)
      - "pm25", "pm10", "no2", "o3", "co" → from station["measurements"]
    Only stations with a valid finite value and within MAX_IDW_RADIUS_KM
    are included.
    """
    readings: list[StationReading] = []

    for st in stations:
        try:
            s_lat = float(st["latitude"])
            s_lon = float(st["longitude"])
        except (KeyError, TypeError, ValueError):
            continue

        if not (math.isfinite(s_lat) and math.isfinite(s_lon)):
            continue

        dist = _haversine_km(query_lat, query_lon, s_lat, s_lon)
        if dist > MAX_IDW_RADIUS_KM:
            continue

        # --- extract numeric value ---
        value: Optional[float] = None

        if value_key == "aqi":
            # aqi field may be a dict {"value": int, ...} or plain int/float
            raw = st.get("aqi_value") or st.get("aqi")
            if isinstance(raw, dict):
                raw = raw.get("value")
            try:
                v = float(raw)  # type: ignore[arg-type]
                if math.isfinite(v) and v >= 0:
                    value = v
            except (TypeError, ValueError):
                pass

        else:
            # look inside measurements list
            for m in st.get("measurements", []):
                if m.get("parameter", "").lower() == value_key.lower():
                    try:
                        v = float(m["value"])
                        if math.isfinite(v) and v >= 0:
                            value = v
                    except (TypeError, ValueError):
                        pass
                    break

        if value is None:
            continue

        readings.append(StationReading(
            station_id=str(st.get("id", "unknown")),
            station_name=str(st.get("name", "Station")),
            latitude=s_lat,
            longitude=s_lon,
            distance_km=round(dist, 3),
            value=value,
            source=str(st.get("source", "unknown")),
        ))

    return sorted(readings, key=lambda r: r.distance_km)


# ── IDW ────────────────────────────────────────────────────────────────────

def idw_estimate(
    readings: list[StationReading],
    power: float = IDW_POWER,
) -> InterpolationResult:
    """Inverse Distance Weighting estimate."""

    if not readings:
        return InterpolationResult(
            method="idw",
            estimated_value=None,
            warning="No monitoring stations available for IDW estimation",
        )

    nearby = [r for r in readings if r.distance_km <= MAX_IDW_RADIUS_KM]
    is_covered = sum(1 for r in nearby if r.distance_km <= MAX_COVERAGE_KM) >= MIN_COVERED_STATIONS

    # Exact match: station is virtually at the query point
    for r in nearby:
        if r.distance_km < MIN_DISTANCE_KM:
            return InterpolationResult(
                method="idw",
                estimated_value=round(r.value, 2),
                stations_used=len(nearby),
                nearest_station_km=nearby[0].distance_km,
                is_covered=is_covered,
                warning=f"Query point coincides with station '{r.station_name}'; exact value used",
            )

    weights = [1.0 / (r.distance_km ** power) for r in nearby]
    total_weight = sum(weights)

    if total_weight == 0:
        return InterpolationResult(
            method="idw",
            estimated_value=None,
            warning="All station distances are zero — cannot compute IDW weights",
        )

    estimated = sum(w * r.value for w, r in zip(weights, nearby)) / total_weight

    warning: Optional[str] = None
    if not is_covered:
        warning = (
            f"Limited coverage: fewer than {MIN_COVERED_STATIONS} stations "
            f"within {MAX_COVERAGE_KM} km. Estimate may be unreliable."
        )

    return InterpolationResult(
        method="idw",
        estimated_value=round(estimated, 2),
        stations_used=len(nearby),
        nearest_station_km=nearby[0].distance_km if nearby else None,
        is_covered=is_covered,
        warning=warning,
    )


# ── Kriging ────────────────────────────────────────────────────────────────

def kriging_estimate(
    readings: list[StationReading],
    query_lat: float,
    query_lon: float,
) -> InterpolationResult:
    """
    Ordinary Kriging estimate via PyKrige.
    Falls back gracefully when there are too few stations or the
    variogram fit fails.
    """
    nearby = [r for r in readings if r.distance_km <= MAX_IDW_RADIUS_KM]
    is_covered = sum(1 for r in nearby if r.distance_km <= MAX_COVERAGE_KM) >= MIN_COVERED_STATIONS

    if len(nearby) < MIN_KRIGING_STATIONS:
        fallback = idw_estimate(readings)
        fallback.method = "kriging"
        fallback.warning = (
            f"Only {len(nearby)} station(s) available — "
            f"Kriging requires at least {MIN_KRIGING_STATIONS}. "
            "IDW fallback used."
        )
        return fallback

    try:
        from pykrige.ok import OrdinaryKriging  # lazy import — only when needed

        lats = np.array([r.latitude for r in nearby], dtype=float)
        lons = np.array([r.longitude for r in nearby], dtype=float)
        values = np.array([r.value for r in nearby], dtype=float)

        ok = OrdinaryKriging(
            lons, lats, values,
            variogram_model="exponential",
            verbose=False,
            enable_plotting=False,
        )

        z, sigma2 = ok.execute(
            "points",
            np.array([query_lon]),
            np.array([query_lat]),
        )

        estimated = float(z[0])
        variance = float(sigma2[0])

        # clamp to physically reasonable range
        estimated = max(0.0, min(500.0, estimated))

        warning: Optional[str] = None
        if not is_covered:
            warning = (
                f"Limited coverage: fewer than {MIN_COVERED_STATIONS} stations "
                f"within {MAX_COVERAGE_KM} km. Kriging estimate may be unreliable."
            )

        return InterpolationResult(
            method="kriging",
            estimated_value=round(estimated, 2),
            variance=round(variance, 4),
            stations_used=len(nearby),
            nearest_station_km=nearby[0].distance_km if nearby else None,
            is_covered=is_covered,
            warning=warning,
        )

    except Exception as exc:
        logger.warning("Kriging failed (%s); falling back to IDW", exc)
        fallback = idw_estimate(readings)
        fallback.method = "kriging"
        fallback.warning = f"Kriging failed ({exc}); IDW fallback used."
        return fallback


# ── Comparison ─────────────────────────────────────────────────────────────

def compare_methods(
    readings: list[StationReading],
    query_lat: float,
    query_lon: float,
    reference_value: Optional[float] = None,
) -> ComparisonResult:
    """Run both methods and optionally compute errors against a known value."""
    idw_result = idw_estimate(readings)
    kriging_result = kriging_estimate(readings, query_lat, query_lon)

    idw_error: Optional[float] = None
    kriging_error: Optional[float] = None

    if reference_value is not None:
        if idw_result.estimated_value is not None:
            idw_error = round(abs(idw_result.estimated_value - reference_value), 3)
        if kriging_result.estimated_value is not None:
            kriging_error = round(abs(kriging_result.estimated_value - reference_value), 3)

    return ComparisonResult(
        idw=idw_result,
        kriging=kriging_result,
        reference_value=reference_value,
        idw_error=idw_error,
        kriging_error=kriging_error,
        stations=readings,
    )


# ── Heatmap grid ───────────────────────────────────────────────────────────

def build_heatmap_grid(
    readings: list[StationReading],
    bounds: tuple[float, float, float, float],  # (lat_min, lon_min, lat_max, lon_max)
    n_lat: int = 10,
    n_lon: int = 10,
    method: str = "idw",
) -> list[dict]:
    """
    Estimate AQI on a regular lat/lon grid over the given bounding box.
    Returns a list of {lat, lon, aqi, is_covered} dicts suitable for
    building a frontend heatmap layer.
    """
    lat_min, lon_min, lat_max, lon_max = bounds
    grid = []

    for i, lat in enumerate(np.linspace(lat_min, lat_max, n_lat)):
        for j, lon in enumerate(np.linspace(lon_min, lon_max, n_lon)):
            # re-compute distances from this grid point
            point_readings = []
            for r in readings:
                d = _haversine_km(float(lat), float(lon), r.latitude, r.longitude)
                point_readings.append(StationReading(
                    station_id=r.station_id,
                    station_name=r.station_name,
                    latitude=r.latitude,
                    longitude=r.longitude,
                    distance_km=d,
                    value=r.value,
                    source=r.source,
                ))
            point_readings.sort(key=lambda r: r.distance_km)

            if method == "kriging":
                result = kriging_estimate(point_readings, float(lat), float(lon))
            else:
                result = idw_estimate(point_readings)

            grid.append({
                "lat": round(float(lat), 5),
                "lon": round(float(lon), 5),
                "aqi": result.estimated_value,
                "is_covered": result.is_covered,
            })

    return grid

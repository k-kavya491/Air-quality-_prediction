"""
Route Pollution Estimation Service.

For each route returned by the routing client:
  1. Divide the waypoints into N equally-spaced segments.
  2. At each segment midpoint, fetch nearby AQI stations and estimate
     AQI using IDW (from the existing interpolation service).
     Results are cached by 0.1° grid cell to avoid duplicate API calls
     for nearby points across multiple routes.
  3. Assign time-in-segment proportional to total route duration.
  4. Compute exposure = Σ(AQI_i × time_i_hours) for each segment.
  5. Return per-route summaries and a ranked comparison.

Exposure unit: AQI·hours  (dimensionless but meaningful for comparison)
"""

from __future__ import annotations

import logging
import math
from concurrent.futures import ThreadPoolExecutor, as_completed, wait, FIRST_COMPLETED
from typing import Optional

from ingestion.errors import ExternalAPIError
from services import air_quality as aq_service
from services.interpolation import build_station_readings, idw_estimate

logger = logging.getLogger(__name__)

# How many sample points to evaluate per route
SEGMENTS_PER_ROUTE = 5

# AQI to use when a point has no coverage (conservative assumption)
FALLBACK_AQI = 100.0

# Maximum number of routes to process
MAX_ROUTES = 3

# Grid resolution for AQI cache (degrees) — ~11 km cell
_CACHE_GRID = 0.1

# In-memory AQI cache: grid_key → (aqi, is_covered, source)
_aqi_cache: dict[str, tuple[Optional[float], bool, str]] = {}


# ── Helpers ────────────────────────────────────────────────────────────────

def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(max(0.0, a)))


def _sample_waypoints(
    waypoints: list[dict],
    n: int,
) -> list[dict]:
    """
    Return n evenly-spaced sample points along the waypoint polyline.
    Each output point is {lat, lon, fraction_along_route (0–1)}.
    """
    if len(waypoints) < 2:
        return [{"lat": waypoints[0]["lat"], "lon": waypoints[0]["lon"], "frac": 0.5}]

    # Compute cumulative arc-length
    cum = [0.0]
    for i in range(1, len(waypoints)):
        d = _haversine_km(
            waypoints[i - 1]["lat"], waypoints[i - 1]["lon"],
            waypoints[i]["lat"],     waypoints[i]["lon"],
        )
        cum.append(cum[-1] + d)

    total = cum[-1]
    if total == 0:
        return [{"lat": waypoints[0]["lat"], "lon": waypoints[0]["lon"], "frac": 0.5}]

    # Sample at midpoints of n equal intervals
    samples = []
    for s in range(n):
        target = total * (s + 0.5) / n
        # Binary-search for the segment containing this distance
        lo, hi = 0, len(cum) - 2
        while lo < hi:
            mid = (lo + hi) // 2
            if cum[mid + 1] < target:
                lo = mid + 1
            else:
                hi = mid
        seg_start, seg_end = cum[lo], cum[lo + 1]
        seg_len = seg_end - seg_start
        t = (target - seg_start) / seg_len if seg_len > 0 else 0.5
        lat = waypoints[lo]["lat"] + t * (waypoints[lo + 1]["lat"] - waypoints[lo]["lat"])
        lon = waypoints[lo]["lon"] + t * (waypoints[lo + 1]["lon"] - waypoints[lo]["lon"])
        samples.append({"lat": lat, "lon": lon, "frac": (s + 0.5) / n})

    return samples


def _grid_key(lat: float, lon: float) -> str:
    """Round to 0.1° grid cell for caching."""
    return f"{round(lat / _CACHE_GRID) * _CACHE_GRID:.2f},{round(lon / _CACHE_GRID) * _CACHE_GRID:.2f}"


def _aqi_at_point(lat: float, lon: float) -> tuple[Optional[float], bool, str]:
    """
    Estimate AQI at (lat, lon) using live station data + IDW.
    Results are cached per 0.1° grid cell (~11 km) to avoid duplicate calls.
    Returns (aqi_value, is_covered, source_note).
    """
    key = _grid_key(lat, lon)
    if key in _aqi_cache:
        return _aqi_cache[key]

    try:
        result = aq_service.get_current_air_quality(lat, lon)
    except Exception as exc:
        logger.debug("AQI fetch failed at (%.4f, %.4f): %s", lat, lon, exc)
        cached = (None, False, "fetch_failed")
        _aqi_cache[key] = cached
        return cached

    stations = result.get("stations", [])
    aqi_info = result.get("aqi")

    for st in stations:
        if "aqi_value" not in st and aqi_info:
            st["aqi_value"] = aqi_info.get("value")

    readings = build_station_readings(stations, lat, lon, value_key="aqi")
    idw = idw_estimate(readings)

    cached = (idw.estimated_value, idw.is_covered, "idw")
    _aqi_cache[key] = cached
    return cached


# ── Segment analysis ────────────────────────────────────────────────────────

def analyse_route(route: dict) -> dict:
    """
    Analyse a single route dict (from routing_client.fetch_routes).
    Returns the route dict enriched with:
        segments         list of per-segment analysis
        avg_aqi          float   mean AQI across segments
        total_exposure   float   Σ(AQI_i × time_i_hours)
        uncovered_pct    float   % segments without sufficient station coverage
        warnings         list[str]
    """
    waypoints = route["waypoints"]
    duration_s = route["duration_s"]
    warnings: list[str] = []

    n = min(SEGMENTS_PER_ROUTE, max(2, len(waypoints)))
    samples = _sample_waypoints(waypoints, n)

    time_per_segment_s = duration_s / len(samples) if samples else 0
    segments = []
    aqi_values = []
    uncovered = 0

    # Fetch AQI for all segments concurrently, with a 25s per-call timeout
    with ThreadPoolExecutor(max_workers=min(len(samples), 10)) as pool:
        future_to_idx = {
            pool.submit(_aqi_at_point, pt["lat"], pt["lon"]): i
            for i, pt in enumerate(samples)
        }
        results_by_idx: dict[int, tuple[Optional[float], bool, str]] = {}
        for future in as_completed(future_to_idx, timeout=30):
            idx = future_to_idx[future]
            try:
                results_by_idx[idx] = future.result(timeout=25)
            except Exception as exc:
                logger.debug("Segment %d AQI fetch raised: %s", idx, exc)
                results_by_idx[idx] = (None, False, "fetch_failed")
        # Fill any that timed out with fallback
        for i in range(len(samples)):
            if i not in results_by_idx:
                results_by_idx[i] = (None, False, "timeout")

    for i, pt in enumerate(samples):
        aqi, is_covered, source = results_by_idx[i]

        if aqi is None:
            aqi = FALLBACK_AQI
            warnings.append(
                f"Segment {i + 1}: AQI unavailable, used fallback ({FALLBACK_AQI})"
            )
        if not is_covered:
            uncovered += 1

        time_h = time_per_segment_s / 3600.0
        exposure = round(aqi * time_h, 4)

        segments.append({
            "segment_index": i + 1,
            "lat": round(pt["lat"], 5),
            "lon": round(pt["lon"], 5),
            "estimated_aqi": round(aqi, 2),
            "time_seconds": round(time_per_segment_s, 1),
            "exposure_aqi_hours": exposure,
            "is_covered": is_covered,
            "aqi_source": source,
        })
        aqi_values.append(aqi)

    avg_aqi = round(sum(aqi_values) / len(aqi_values), 2) if aqi_values else None
    total_exposure = round(sum(s["exposure_aqi_hours"] for s in segments), 4)
    uncovered_pct = round(100.0 * uncovered / len(segments), 1) if segments else 0.0

    if uncovered_pct > 50:
        warnings.append(
            f"{uncovered_pct:.0f}% of segments have limited monitoring coverage — "
            "exposure estimate is approximate"
        )

    return {
        **route,
        "segments": segments,
        "avg_aqi": avg_aqi,
        "total_exposure": total_exposure,
        "uncovered_pct": uncovered_pct,
        "warnings": warnings,
    }


# ── Route comparison ────────────────────────────────────────────────────────

def compare_routes(routes: list[dict]) -> dict:
    """
    Analyse each route and rank by total_exposure (ascending).
    Returns a comparison summary dict.
    """
    if not routes:
        raise ValueError("No routes to analyse")

    analysed = [analyse_route(r) for r in routes[:MAX_ROUTES]]

    # Rank by exposure (lower = less pollution exposure)
    ranked = sorted(analysed, key=lambda r: r["total_exposure"])

    best = ranked[0]
    comparison = []
    for r in ranked:
        is_best = r["label"] == best["label"]
        comparison.append({
            "label": r["label"],
            "distance_km": round(r["distance_m"] / 1000, 2),
            "duration_min": round(r["duration_s"] / 60, 1),
            "avg_aqi": r["avg_aqi"],
            "total_exposure": r["total_exposure"],
            "uncovered_pct": r["uncovered_pct"],
            "is_recommended": is_best,
            "warnings": r["warnings"],
        })

    return {
        "routes": analysed,
        "comparison": comparison,
        "recommended_label": best["label"],
        "recommended_reason": (
            f"{best['label']} has the lowest estimated pollution exposure "
            f"({best['total_exposure']:.3f} AQI·hours over "
            f"{round(best['distance_m'] / 1000, 1)} km)"
        ) if len(ranked) > 1 else (
            "Only one route available — no comparison possible"
        ),
    }

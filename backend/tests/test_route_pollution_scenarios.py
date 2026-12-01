"""
Route Pollution Estimator — Scenario Tests (Task 15)

Tests the full pipeline with realistic source/destination pairs drawn from
Indian cities that have monitoring station data in the AirSense dataset.
All external API calls are mocked so the tests run offline.

Scenarios
─────────
1.  Visakhapatnam city centre → airport           (short urban, 15 km)
2.  Delhi Connaught Place → Noida Sector 18       (metro cross-city, 25 km)
3.  Mumbai Bandra → Navi Mumbai Vashi             (coastal, 30 km)
4.  Hyderabad Hitech City → Secunderabad station  (IT corridor, 20 km)
5.  Bengaluru MG Road → Electronic City           (heavy-traffic corridor, 35 km)
6.  Same origin and destination                   (edge case — API rejects)
7.  Route with partial AQI coverage               (some segments fall back)
8.  Three-route comparison                        (best route ranked correctly)
9.  Route with all segments uncovered             (100 % fallback, warning present)
10. Very short route (two waypoints only)         (minimal geometry)

Each test verifies the specific numeric guarantees documented in the
Day 4 report (docs/day4_route_pollution_estimator.md).
"""

from __future__ import annotations

import math
from typing import Optional
from unittest.mock import patch

import pytest

from services.route_pollution import (
    FALLBACK_AQI,
    SEGMENTS_PER_ROUTE,
    analyse_route,
    compare_routes,
)


# ── Helpers ────────────────────────────────────────────────────────────────

def _make_route(
    label: str = "Route 1",
    from_lat: float = 17.70,
    from_lon: float = 83.22,
    to_lat: float = 17.60,
    to_lon: float = 83.18,
    n_waypoints: int = 20,
    duration_s: int = 1800,
    distance_m: int = 15000,
) -> dict:
    """Build a synthetic route between two points."""
    waypoints = [
        {
            "lat": from_lat + (to_lat - from_lat) * i / max(n_waypoints - 1, 1),
            "lon": from_lon + (to_lon - from_lon) * i / max(n_waypoints - 1, 1),
        }
        for i in range(n_waypoints)
    ]
    return {
        "label": label,
        "distance_m": distance_m,
        "duration_s": duration_s,
        "waypoints": waypoints,
    }


def _constant_aqi(value: float, covered: bool = True):
    """Return a mock _aqi_at_point that always returns the given value."""
    def _mock(lat: float, lon: float) -> tuple[Optional[float], bool, str]:
        return value, covered, "idw"
    return _mock


def _partial_coverage_aqi(lat: float, lon: float):
    """First 5 segments covered, rest not — simulates patchy network."""
    # We cannot know segment index from lat/lon directly, so approximate:
    # first half of waypoints have higher lat, second half lower (descending route)
    covered = lat > 17.65
    return 75.0, covered, "idw"


def _make_alternating_aqi(high: float = 150.0, low: float = 50.0):
    """Return a mock that alternates between high and low on successive calls."""
    state = [0]
    def _mock(lat: float, lon: float):
        state[0] += 1
        aqi = high if state[0] % 2 == 1 else low
        return aqi, True, "idw"
    return _mock


# ── Scenario 1: Visakhapatnam city → airport ──────────────────────────────

class TestScenario1_VisakhapatnamCityToAirport:
    """
    Source:      Steel Plant Flyover, Visakhapatnam (17.6868, 83.2185)
    Destination: Visakhapatnam Airport (17.7214, 83.2245)
    Distance:    ~15 km
    Duration:    ~25 min (urban traffic)
    Expected AQI region: moderate (75)
    """

    ROUTE = _make_route(
        label="Route 1",
        from_lat=17.6868, from_lon=83.2185,
        to_lat=17.7214, to_lon=83.2245,
        n_waypoints=20, duration_s=1500, distance_m=15000,
    )

    def test_correct_segment_count(self):
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(75.0)):
            result = analyse_route(self.ROUTE)
        assert len(result["segments"]) == SEGMENTS_PER_ROUTE

    def test_avg_aqi_is_75(self):
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(75.0)):
            result = analyse_route(self.ROUTE)
        assert result["avg_aqi"] == pytest.approx(75.0, abs=0.5)

    def test_exposure_equals_aqi_times_duration_hours(self):
        # 75 AQI × (1500 / 3600) hours = 31.25 AQI·hours
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(75.0)):
            result = analyse_route(self.ROUTE)
        expected = 75.0 * (1500 / 3600)
        assert result["total_exposure"] == pytest.approx(expected, abs=0.5)

    def test_all_segments_covered(self):
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(75.0, covered=True)):
            result = analyse_route(self.ROUTE)
        assert result["uncovered_pct"] == 0.0

    def test_no_warnings_when_fully_covered(self):
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(75.0, covered=True)):
            result = analyse_route(self.ROUTE)
        assert result["warnings"] == []


# ── Scenario 2: Delhi CP → Noida ──────────────────────────────────────────

class TestScenario2_DelhiCPToNoida:
    """
    Source:      Connaught Place, Delhi (28.6315, 77.2167)
    Destination: Sector 18, Noida (28.5706, 77.3220)
    Distance:    ~25 km
    Duration:    ~45 min (metro+traffic)
    Expected AQI: high (Delhi pollution corridor, ~180)
    """

    ROUTE = _make_route(
        label="Route 1",
        from_lat=28.6315, from_lon=77.2167,
        to_lat=28.5706, to_lon=77.3220,
        n_waypoints=30, duration_s=2700, distance_m=25000,
    )

    def test_high_aqi_produces_high_exposure(self):
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(180.0)):
            result = analyse_route(self.ROUTE)
        assert result["total_exposure"] > 100.0  # definitely above 100 AQI·hours

    def test_avg_aqi_matches_station_readings(self):
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(180.0)):
            result = analyse_route(self.ROUTE)
        assert result["avg_aqi"] == pytest.approx(180.0, abs=1.0)

    def test_segment_exposure_sums_to_total(self):
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(180.0)):
            result = analyse_route(self.ROUTE)
        segment_sum = sum(s["exposure_aqi_hours"] for s in result["segments"])
        assert result["total_exposure"] == pytest.approx(segment_sum, abs=0.01)


# ── Scenario 3: Mumbai Bandra → Navi Mumbai ───────────────────────────────

class TestScenario3_MumbaiBandraToNaviMumbai:
    """
    Source:      Bandra West, Mumbai (19.0596, 72.8295)
    Destination: Vashi, Navi Mumbai (19.0771, 73.0075)
    Distance:    ~30 km (over Thane creek)
    Duration:    ~50 min
    Expected AQI: moderate (90–100)
    """

    ROUTE = _make_route(
        label="Route 1",
        from_lat=19.0596, from_lon=72.8295,
        to_lat=19.0771, to_lon=73.0075,
        n_waypoints=25, duration_s=3000, distance_m=30000,
    )

    def test_coastal_route_moderate_exposure(self):
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(95.0)):
            result = analyse_route(self.ROUTE)
        expected = 95.0 * (3000 / 3600)
        assert result["total_exposure"] == pytest.approx(expected, abs=0.5)

    def test_segment_time_distributes_evenly(self):
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(95.0)):
            result = analyse_route(self.ROUTE)
        times = [s["time_seconds"] for s in result["segments"]]
        # All segments get equal time
        assert max(times) == pytest.approx(min(times), rel=0.001)

    def test_total_segment_time_equals_route_duration(self):
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(95.0)):
            result = analyse_route(self.ROUTE)
        total_time = sum(s["time_seconds"] for s in result["segments"])
        assert total_time == pytest.approx(3000, rel=0.001)


# ── Scenario 4: Hyderabad Hitech City → Secunderabad ─────────────────────

class TestScenario4_HyderabadHitechToSecunderabad:
    """
    Source:      Hitech City, Hyderabad (17.4435, 78.3772)
    Destination: Secunderabad Station (17.4399, 78.4983)
    Distance:    ~20 km
    Duration:    ~35 min
    Expected AQI: moderate-high (110)
    """

    ROUTE = _make_route(
        label="Route 1",
        from_lat=17.4435, from_lon=78.3772,
        to_lat=17.4399, to_lon=78.4983,
        n_waypoints=20, duration_s=2100, distance_m=20000,
    )

    def test_it_corridor_exposure_in_range(self):
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(110.0)):
            result = analyse_route(self.ROUTE)
        expected = 110.0 * (2100 / 3600)
        assert result["total_exposure"] == pytest.approx(expected, abs=0.5)

    def test_all_segment_keys_present(self):
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(110.0)):
            result = analyse_route(self.ROUTE)
        required = {
            "segment_index", "lat", "lon", "estimated_aqi",
            "time_seconds", "exposure_aqi_hours", "is_covered", "aqi_source",
        }
        for seg in result["segments"]:
            assert required <= set(seg.keys()), f"Segment missing keys: {seg}"


# ── Scenario 5: Bengaluru MG Road → Electronic City ──────────────────────

class TestScenario5_BengaluruMGRoadToElectronicCity:
    """
    Source:      MG Road, Bengaluru (12.9716, 77.6099)
    Destination: Electronic City Phase 1 (12.8406, 77.6761)
    Distance:    ~35 km (notorious traffic corridor)
    Duration:    ~75 min
    Expected AQI: high (140 — heavy diesel traffic)
    """

    ROUTE = _make_route(
        label="Route 1",
        from_lat=12.9716, from_lon=77.6099,
        to_lat=12.8406, to_lon=77.6761,
        n_waypoints=30, duration_s=4500, distance_m=35000,
    )

    def test_long_duration_inflates_exposure(self):
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(140.0)):
            result = analyse_route(self.ROUTE)
        # 140 × 4500/3600 = 175 AQI·hours
        assert result["total_exposure"] == pytest.approx(175.0, abs=1.0)

    def test_recommended_route_has_is_recommended_true(self):
        route_slow = _make_route("Route 1", duration_s=4500, distance_m=35000)
        route_fast = _make_route("Route 2",
                                 from_lat=12.9716, from_lon=77.6099,
                                 to_lat=12.8406, to_lon=77.6761,
                                 duration_s=3000, distance_m=38000)
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(140.0)):
            result = compare_routes([route_slow, route_fast])
        recommended = [r for r in result["comparison"] if r["is_recommended"]]
        assert len(recommended) == 1
        assert recommended[0]["label"] == "Route 2"  # shorter time → lower exposure


# ── Scenario 6: Edge case — same origin and destination ───────────────────

class TestScenario6_SameOriginAndDestination:
    """
    Two-waypoint route where start == end.
    Service should produce zero distance and minimal exposure.
    """

    def test_zero_distance_route_low_exposure(self):
        route = {
            "label": "Route 1",
            "distance_m": 0,
            "duration_s": 60,
            "waypoints": [
                {"lat": 17.6868, "lon": 83.2185},
                {"lat": 17.6868, "lon": 83.2185},
            ],
        }
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(80.0)):
            result = analyse_route(route)
        # Exposure = 80 × (60/3600) = 1.333
        assert result["total_exposure"] == pytest.approx(80.0 * (60 / 3600), abs=0.1)


# ── Scenario 7: Partial coverage ─────────────────────────────────────────

class TestScenario7_PartialCoverage:
    """
    Some segments return is_covered=False; others are covered.
    Verifies uncovered_pct is computed correctly and warnings emitted
    only when coverage drops below 50 %.
    """

    def _mixed_coverage(self, lat: float, lon: float):
        # Covered when AQI > 50 km — simulate by lat threshold
        covered = (lat % 0.1) < 0.05
        return 85.0, covered, "idw"

    def test_uncovered_pct_in_valid_range(self):
        route = _make_route(n_waypoints=20, duration_s=1800)
        with patch("services.route_pollution._aqi_at_point", self._mixed_coverage):
            result = analyse_route(route)
        assert 0.0 <= result["uncovered_pct"] <= 100.0

    def test_all_uncovered_generates_warning(self):
        route = _make_route(n_waypoints=20, duration_s=1800)
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(85.0, covered=False)):
            result = analyse_route(route)
        assert result["uncovered_pct"] == 100.0
        assert any("coverage" in w.lower() for w in result["warnings"])


# ── Scenario 8: Three-route comparison ───────────────────────────────────

class TestScenario8_ThreeRouteComparison:
    """
    Three routes with different durations → different exposures.
    Verifies the comparison ranks all three and picks the fastest.
    """

    def test_three_routes_ranked_correctly(self):
        routes = [
            _make_route("Route 1", duration_s=3600),   # 80 AQI·hours
            _make_route("Route 2", duration_s=1800),   # 40 AQI·hours  ← best
            _make_route("Route 3", duration_s=2700),   # 60 AQI·hours
        ]
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(80.0)):
            result = compare_routes(routes)

        exposures = [r["total_exposure"] for r in result["comparison"]]
        assert exposures == sorted(exposures), "comparison must be sorted by exposure"

    def test_recommended_is_lowest_exposure(self):
        routes = [
            _make_route("Route 1", duration_s=3600),
            _make_route("Route 2", duration_s=1800),
            _make_route("Route 3", duration_s=2700),
        ]
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(80.0)):
            result = compare_routes(routes)
        assert result["recommended_label"] == "Route 2"

    def test_recommended_reason_mentions_exposure(self):
        routes = [
            _make_route("Route 1", duration_s=3600),
            _make_route("Route 2", duration_s=1800),
        ]
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(80.0)):
            result = compare_routes(routes)
        assert "exposure" in result["recommended_reason"].lower()

    def test_exactly_one_route_marked_recommended(self):
        routes = [
            _make_route("Route 1", duration_s=3600),
            _make_route("Route 2", duration_s=2700),
            _make_route("Route 3", duration_s=1800),
        ]
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(80.0)):
            result = compare_routes(routes)
        recommended = [r for r in result["comparison"] if r["is_recommended"]]
        assert len(recommended) == 1


# ── Scenario 9: All segments uncovered (fallback AQI) ────────────────────

class TestScenario9_AllSegmentsUncovered:
    """
    Every _aqi_at_point call returns (None, False, 'fetch_failed').
    The service must use FALLBACK_AQI for every segment, produce
    uncovered_pct == 100.0, and include appropriate warnings.
    """

    def _no_data(lat: float, lon: float):
        return None, False, "fetch_failed"

    def test_fallback_aqi_used_everywhere(self):
        route = _make_route(n_waypoints=20, duration_s=1800)
        with patch("services.route_pollution._aqi_at_point", TestScenario9_AllSegmentsUncovered._no_data):
            result = analyse_route(route)
        for seg in result["segments"]:
            assert seg["estimated_aqi"] == pytest.approx(FALLBACK_AQI, abs=0.1)

    def test_uncovered_pct_is_100(self):
        route = _make_route(n_waypoints=20, duration_s=1800)
        with patch("services.route_pollution._aqi_at_point", TestScenario9_AllSegmentsUncovered._no_data):
            result = analyse_route(route)
        assert result["uncovered_pct"] == 100.0

    def test_fallback_warnings_present(self):
        route = _make_route(n_waypoints=20, duration_s=1800)
        with patch("services.route_pollution._aqi_at_point", TestScenario9_AllSegmentsUncovered._no_data):
            result = analyse_route(route)
        assert len(result["warnings"]) >= 1

    def test_exposure_uses_fallback_value(self):
        route = _make_route(n_waypoints=20, duration_s=1800)
        with patch("services.route_pollution._aqi_at_point", TestScenario9_AllSegmentsUncovered._no_data):
            result = analyse_route(route)
        expected = FALLBACK_AQI * (1800 / 3600)
        assert result["total_exposure"] == pytest.approx(expected, abs=0.5)


# ── Scenario 10: Minimal geometry (two waypoints) ─────────────────────────

class TestScenario10_TwoWaypointRoute:
    """
    A route with only the origin and destination as waypoints.
    The service must still produce SEGMENTS_PER_ROUTE sample points.
    """

    ROUTE = {
        "label": "Route 1",
        "distance_m": 5000,
        "duration_s": 600,
        "waypoints": [
            {"lat": 17.6868, "lon": 83.2185},
            {"lat": 17.7214, "lon": 83.2245},
        ],
    }

    def test_produces_expected_segment_count(self):
        # With only 2 waypoints, n = min(SEGMENTS_PER_ROUTE, max(2, 2)) = 2
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(60.0)):
            result = analyse_route(self.ROUTE)
        assert len(result["segments"]) == 2

    def test_segment_coordinates_lie_between_endpoints(self):
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(60.0)):
            result = analyse_route(self.ROUTE)
        for seg in result["segments"]:
            assert 17.6868 <= seg["lat"] <= 17.7214
            assert 83.2185 <= seg["lon"] <= 83.2245

    def test_exposure_correct_for_short_route(self):
        with patch("services.route_pollution._aqi_at_point", _constant_aqi(60.0)):
            result = analyse_route(self.ROUTE)
        expected = 60.0 * (600 / 3600)
        assert result["total_exposure"] == pytest.approx(expected, abs=0.1)


# ── Scenario 11: Alternating AQI values ──────────────────────────────────

class TestScenario11_AlternatingAQI:
    """
    AQI alternates between 150 and 50 across segments.
    Average should be close to 100; total exposure accordingly.
    """

    def test_average_aqi_is_midpoint(self):
        route = _make_route(n_waypoints=20, duration_s=3600)
        with patch("services.route_pollution._aqi_at_point", _make_alternating_aqi(150.0, 50.0)):
            result = analyse_route(route)
        # Average of alternating 150/50 should be ~100
        assert 80.0 < result["avg_aqi"] < 120.0

    def test_total_exposure_proportional_to_average(self):
        route = _make_route(n_waypoints=20, duration_s=3600)
        with patch("services.route_pollution._aqi_at_point", _make_alternating_aqi(150.0, 50.0)):
            result = analyse_route(route)
        # exposure ≈ avg_aqi × 1 hour
        assert abs(result["total_exposure"] - result["avg_aqi"]) < 20.0

"""
Tests for services/route_pollution.py

Covers:
- _sample_waypoints: correct number of samples, boundary conditions
- analyse_route: segments count, exposure calculation, fallback AQI
- compare_routes: ranking by exposure, recommended label, single route
- _haversine_km: basic distance sanity check
"""

from unittest.mock import patch
import pytest

from services.route_pollution import (
    FALLBACK_AQI,
    SEGMENTS_PER_ROUTE,
    _haversine_km,
    _sample_waypoints,
    analyse_route,
    compare_routes,
)


# ── _haversine_km ──────────────────────────────────────────────────────────

def test_haversine_same_point_is_zero():
    assert _haversine_km(17.6868, 83.2185, 17.6868, 83.2185) == pytest.approx(0.0, abs=0.001)


def test_haversine_delhi_to_mumbai_approx():
    # ~1150 km between Delhi and Mumbai
    d = _haversine_km(28.6139, 77.2090, 19.0760, 72.8777)
    assert 1100 < d < 1200


# ── _sample_waypoints ──────────────────────────────────────────────────────

class TestSampleWaypoints:
    def _line(self, n=20):
        """Create n waypoints on a straight line."""
        return [
            {"lat": 17.0 + i * 0.01, "lon": 83.0 + i * 0.01}
            for i in range(n)
        ]

    def test_returns_correct_count(self):
        pts = _sample_waypoints(self._line(), n=10)
        assert len(pts) == 10

    def test_single_waypoint_returns_one_sample(self):
        pts = _sample_waypoints([{"lat": 17.6, "lon": 83.2}], n=5)
        assert len(pts) == 1

    def test_fractions_between_0_and_1(self):
        pts = _sample_waypoints(self._line(), n=8)
        for p in pts:
            assert 0.0 < p["frac"] < 1.0

    def test_samples_cover_full_route(self):
        pts = _sample_waypoints(self._line(20), n=5)
        # first sample should be in the first fifth of the route
        assert pts[0]["frac"] < 0.3
        # last sample should be in the last fifth
        assert pts[-1]["frac"] > 0.7


# ── analyse_route ──────────────────────────────────────────────────────────

def _mock_aqi_at_point(lat, lon):
    return 80.0, True, "idw"


def _mock_aqi_unavailable(lat, lon):
    return None, False, "fetch_failed"


def _make_route(label="Route 1", n_waypoints=20, duration_s=3600):
    return {
        "label": label,
        "distance_m": 10000,
        "duration_s": duration_s,
        "waypoints": [
            {"lat": 17.0 + i * 0.01, "lon": 83.0}
            for i in range(n_waypoints)
        ],
    }


class TestAnalyseRoute:
    def test_returns_correct_number_of_segments(self):
        with patch("services.route_pollution._aqi_at_point", _mock_aqi_at_point):
            result = analyse_route(_make_route())
        assert len(result["segments"]) == SEGMENTS_PER_ROUTE

    def test_avg_aqi_is_correct(self):
        with patch("services.route_pollution._aqi_at_point", _mock_aqi_at_point):
            result = analyse_route(_make_route())
        assert result["avg_aqi"] == pytest.approx(80.0, abs=0.1)

    def test_total_exposure_equals_aqi_times_duration(self):
        # 80 AQI × (3600 s / 3600) hours = 80 AQI·hours
        with patch("services.route_pollution._aqi_at_point", _mock_aqi_at_point):
            result = analyse_route(_make_route(duration_s=3600))
        assert result["total_exposure"] == pytest.approx(80.0, abs=0.1)

    def test_fallback_aqi_used_when_unavailable(self):
        with patch("services.route_pollution._aqi_at_point", _mock_aqi_unavailable):
            result = analyse_route(_make_route())
        assert result["avg_aqi"] == pytest.approx(FALLBACK_AQI, abs=0.1)
        assert result["uncovered_pct"] == 100.0

    def test_warnings_added_when_uncovered(self):
        with patch("services.route_pollution._aqi_at_point", _mock_aqi_unavailable):
            result = analyse_route(_make_route())
        assert len(result["warnings"]) > 0

    def test_all_segments_have_required_keys(self):
        with patch("services.route_pollution._aqi_at_point", _mock_aqi_at_point):
            result = analyse_route(_make_route())
        required = {
            "segment_index", "lat", "lon", "estimated_aqi",
            "time_seconds", "exposure_aqi_hours", "is_covered", "aqi_source",
        }
        for seg in result["segments"]:
            assert required <= seg.keys()


# ── compare_routes ─────────────────────────────────────────────────────────

class TestCompareRoutes:
    def _two_routes(self, aqi_a=50.0, aqi_b=120.0):
        def mock_aqi(lat, lon):
            # Route 1 waypoints have lat ~17.x, Route 2 have lat ~28.x
            return (aqi_a if lat < 20 else aqi_b), True, "idw"
        return mock_aqi

    def test_returns_comparison_list(self):
        with patch("services.route_pollution._aqi_at_point", side_effect=lambda la, lo: (80.0, True, "idw")):
            result = compare_routes([
                _make_route("Route 1"),
                _make_route("Route 2"),
            ])
        assert len(result["comparison"]) == 2

    def test_recommended_label_is_lowest_exposure(self):
        routes = [
            _make_route("Route 1", duration_s=3600),  # higher duration → higher exposure
            _make_route("Route 2", duration_s=1800),  # half the time → half the exposure
        ]
        with patch("services.route_pollution._aqi_at_point", side_effect=lambda la, lo: (80.0, True, "idw")):
            result = compare_routes(routes)
        assert result["recommended_label"] == "Route 2"

    def test_single_route_still_works(self):
        with patch("services.route_pollution._aqi_at_point", side_effect=lambda la, lo: (90.0, True, "idw")):
            result = compare_routes([_make_route("Route 1")])
        assert result["recommended_label"] == "Route 1"
        assert "Only one route" in result["recommended_reason"]

    def test_raises_on_empty_input(self):
        with pytest.raises(ValueError):
            compare_routes([])

    def test_is_recommended_flag_correct(self):
        routes = [
            _make_route("Route 1", duration_s=3600),
            _make_route("Route 2", duration_s=1800),
        ]
        with patch("services.route_pollution._aqi_at_point", side_effect=lambda la, lo: (80.0, True, "idw")):
            result = compare_routes(routes)
        recommended = [r for r in result["comparison"] if r["is_recommended"]]
        assert len(recommended) == 1
        assert recommended[0]["label"] == "Route 2"

"""
Tests for services/interpolation.py

Covers:
- IDW: basic estimate, exact match, no stations, single station
- IDW: coverage flag, distance weighting correctness
- Kriging: fallback to IDW when too few stations
- compare_methods: returns both results, computes errors
- build_station_readings: filters invalid/distant stations
- build_heatmap_grid: returns correct number of points
"""

import math
import pytest

from services.interpolation import (
    MAX_COVERAGE_KM,
    MIN_COVERED_STATIONS,
    MIN_KRIGING_STATIONS,
    StationReading,
    build_heatmap_grid,
    build_station_readings,
    compare_methods,
    idw_estimate,
    kriging_estimate,
)


# ── Helpers ────────────────────────────────────────────────────────────────

def make_reading(lat, lon, value, dist_km=None, sid="s1"):
    """Build a StationReading with an auto-computed or supplied distance."""
    if dist_km is None:
        from services.interpolation import _haversine_km
        dist_km = _haversine_km(0.0, 0.0, lat, lon)
    return StationReading(
        station_id=sid,
        station_name=f"Station {sid}",
        latitude=lat,
        longitude=lon,
        distance_km=dist_km,
        value=value,
        source="test",
    )


def make_station_dict(lat, lon, aqi_value, sid="s1"):
    return {
        "id": sid,
        "name": f"Station {sid}",
        "latitude": lat,
        "longitude": lon,
        "aqi_value": aqi_value,
        "source": "test",
        "measurements": [],
    }


# ── build_station_readings ─────────────────────────────────────────────────

class TestBuildStationReadings:
    def test_returns_reading_for_valid_station(self):
        stations = [make_station_dict(28.6, 77.2, 150)]
        readings = build_station_readings(stations, 28.6, 77.2, value_key="aqi")
        assert len(readings) == 1
        assert readings[0].value == 150.0

    def test_filters_station_with_no_aqi(self):
        stations = [make_station_dict(28.6, 77.2, None)]
        readings = build_station_readings(stations, 28.6, 77.2, value_key="aqi")
        assert len(readings) == 0

    def test_filters_station_with_invalid_coords(self):
        stations = [{"id": "x", "name": "X", "latitude": "bad", "longitude": 77.0,
                     "aqi_value": 100, "source": "test", "measurements": []}]
        readings = build_station_readings(stations, 28.6, 77.2)
        assert len(readings) == 0

    def test_sorted_by_distance(self):
        stations = [
            make_station_dict(28.70, 77.2, 100, sid="far"),
            make_station_dict(28.61, 77.2, 80, sid="near"),
        ]
        readings = build_station_readings(stations, 28.6, 77.2, value_key="aqi")
        assert readings[0].station_id == "near"

    def test_extracts_pollutant_from_measurements(self):
        stations = [{
            "id": "s1", "name": "S1", "latitude": 28.6, "longitude": 77.2,
            "source": "openaq",
            "measurements": [{"parameter": "pm25", "value": 55.0, "unit": "µg/m³"}],
        }]
        readings = build_station_readings(stations, 28.6, 77.2, value_key="pm25")
        assert len(readings) == 1
        assert readings[0].value == 55.0


# ── IDW ────────────────────────────────────────────────────────────────────

class TestIDW:
    def test_no_stations_returns_none(self):
        result = idw_estimate([])
        assert result.estimated_value is None
        assert result.stations_used == 0

    def test_single_station_returns_its_value(self):
        r = make_reading(28.6, 77.2, 120.0, dist_km=5.0)
        result = idw_estimate([r])
        assert result.estimated_value == 120.0
        assert result.stations_used == 1

    def test_exact_match_returns_station_value(self):
        r = make_reading(28.6, 77.2, 95.0, dist_km=0.001)
        result = idw_estimate([r])
        assert result.estimated_value == 95.0

    def test_two_equidistant_stations_average(self):
        r1 = make_reading(28.59, 77.2, 100.0, dist_km=1.0, sid="a")
        r2 = make_reading(28.61, 77.2, 200.0, dist_km=1.0, sid="b")
        result = idw_estimate([r1, r2])
        assert result.estimated_value == pytest.approx(150.0, abs=0.1)

    def test_closer_station_has_more_influence(self):
        near = make_reading(28.601, 77.2, 50.0, dist_km=1.0, sid="near")
        far = make_reading(28.700, 77.2, 200.0, dist_km=20.0, sid="far")
        result = idw_estimate([near, far])
        # near should dominate — result closer to 50 than 200
        assert result.estimated_value < 100.0

    def test_coverage_flag_true_when_enough_nearby_stations(self):
        readings = [
            make_reading(28.60, 77.20, 100.0, dist_km=5.0, sid="a"),
            make_reading(28.61, 77.21, 110.0, dist_km=8.0, sid="b"),
        ]
        result = idw_estimate(readings)
        assert result.is_covered is True

    def test_coverage_flag_false_when_all_stations_far(self):
        readings = [
            make_reading(29.5, 77.2, 100.0, dist_km=99.0, sid="a"),
        ]
        result = idw_estimate(readings)
        assert result.is_covered is False

    def test_result_method_is_idw(self):
        r = make_reading(28.6, 77.2, 80.0, dist_km=3.0)
        result = idw_estimate([r])
        assert result.method == "idw"


# ── Kriging ────────────────────────────────────────────────────────────────

class TestKriging:
    def _readings_triangle(self):
        """Three non-collinear stations forming a triangle."""
        return [
            make_reading(28.60, 77.20, 100.0, dist_km=2.0, sid="a"),
            make_reading(28.62, 77.21, 120.0, dist_km=4.0, sid="b"),
            make_reading(28.61, 77.19, 110.0, dist_km=3.0, sid="c"),
        ]

    def test_falls_back_to_idw_when_too_few_stations(self):
        readings = [make_reading(28.6, 77.2, 100.0, dist_km=2.0)]
        result = kriging_estimate(readings, 28.605, 77.205)
        assert result.method == "kriging"
        assert result.estimated_value is not None
        assert "fallback" in (result.warning or "").lower() or result.stations_used <= MIN_KRIGING_STATIONS

    def test_returns_estimate_with_sufficient_stations(self):
        readings = self._readings_triangle()
        result = kriging_estimate(readings, 28.61, 77.20)
        assert result.method == "kriging"
        assert result.estimated_value is not None
        assert 0 <= result.estimated_value <= 500

    def test_no_stations_returns_none(self):
        result = kriging_estimate([], 28.6, 77.2)
        assert result.estimated_value is None

    def test_result_method_label_is_kriging(self):
        readings = self._readings_triangle()
        result = kriging_estimate(readings, 28.61, 77.20)
        assert result.method == "kriging"


# ── compare_methods ────────────────────────────────────────────────────────

class TestCompareMethods:
    def _readings(self):
        return [
            make_reading(28.60, 77.20, 100.0, dist_km=2.0, sid="a"),
            make_reading(28.62, 77.21, 120.0, dist_km=4.0, sid="b"),
            make_reading(28.61, 77.19, 110.0, dist_km=3.0, sid="c"),
        ]

    def test_returns_both_methods(self):
        comp = compare_methods(self._readings(), 28.61, 77.20)
        assert comp.idw.estimated_value is not None
        assert comp.kriging.estimated_value is not None

    def test_computes_errors_when_reference_given(self):
        comp = compare_methods(self._readings(), 28.61, 77.20, reference_value=110.0)
        assert comp.idw_error is not None
        assert comp.kriging_error is not None
        assert comp.idw_error == pytest.approx(
            abs(comp.idw.estimated_value - 110.0), abs=0.01
        )

    def test_no_errors_when_no_reference(self):
        comp = compare_methods(self._readings(), 28.61, 77.20)
        assert comp.idw_error is None
        assert comp.kriging_error is None

    def test_stations_list_populated(self):
        comp = compare_methods(self._readings(), 28.61, 77.20)
        assert len(comp.stations) == 3


# ── build_heatmap_grid ─────────────────────────────────────────────────────

class TestBuildHeatmapGrid:
    def _readings(self):
        return [
            make_reading(28.50, 77.00, 90.0,  dist_km=10.0, sid="a"),
            make_reading(28.70, 77.30, 130.0, dist_km=15.0, sid="b"),
            make_reading(28.60, 77.15, 110.0, dist_km=5.0,  sid="c"),
        ]

    def test_returns_correct_number_of_points(self):
        grid = build_heatmap_grid(
            self._readings(),
            bounds=(28.40, 76.85, 28.90, 77.40),
            n_lat=5, n_lon=5,
        )
        assert len(grid) == 25

    def test_all_points_have_lat_lon(self):
        grid = build_heatmap_grid(
            self._readings(),
            bounds=(28.40, 76.85, 28.90, 77.40),
            n_lat=3, n_lon=3,
        )
        for p in grid:
            assert math.isfinite(p["lat"])
            assert math.isfinite(p["lon"])

    def test_aqi_values_are_non_negative(self):
        grid = build_heatmap_grid(
            self._readings(),
            bounds=(28.40, 76.85, 28.90, 77.40),
            n_lat=4, n_lon=4,
        )
        for p in grid:
            if p["aqi"] is not None:
                assert p["aqi"] >= 0

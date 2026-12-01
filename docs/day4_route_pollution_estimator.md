# AirSense Day 4 — Travel Route Pollution Estimator

## Overview

Day 4 adds the ability to estimate a traveller's pollution exposure along any
road route. Given an origin and destination, the system fetches up to three
alternative routes from TomTom, samples AQI at ten evenly-spaced points along
each one using spatial interpolation, computes a per-route **exposure score**
(`AQI × hours`), and returns a ranked comparison so users can choose the
cleanest path.

---

## 1. Architecture

```
POST /api/route/pollution-estimate
        │
        ▼
ingestion/routing_client.py   ← TomTom Routing API (polyline + summary)
        │
        ▼
services/route_pollution.py   ← segment sampling, AQI look-up, exposure maths
        │
        ├── services/air_quality.py      ← WAQI + OpenAQ station data
        └── services/interpolation.py   ← IDW spatial interpolation
        │
        ▼
schemas/route.py              ← Pydantic request / response models
```

---

## 2. Component Details

### 2.1 Routing Client (`ingestion/routing_client.py`)

Calls the TomTom Calculate Route v1 endpoint with
`maxAlternatives=2` to retrieve up to three routes.

Each returned route contains:
- `label` — "Route 1", "Route 2", "Route 3"
- `distance_m` — total road distance in metres
- `duration_s` — estimated travel time in seconds
- `waypoints` — ordered list of `{lat, lon}` decoded from TomTom leg points

Fallback chain if TomTom returns no leg points:
1. Decode an encoded polyline string (`overview_polyline.points`)
2. Use origin + destination as a two-point route

### 2.2 Route Pollution Service (`services/route_pollution.py`)

**Segment sampling — `_sample_waypoints`**

Divides each route into `SEGMENTS_PER_ROUTE = 10` equal intervals along the
cumulative arc length. The midpoint of each interval is chosen as the sample
coordinate, so the full route is covered without clustering at start/end.

**AQI estimation — `_aqi_at_point`**

For each sample point:
1. Calls `get_current_air_quality(lat, lon)` to fetch nearby stations from
   WAQI and OpenAQ.
2. Passes station readings to `build_station_readings` and `idw_estimate`
   (from `services/interpolation.py`) to produce an IDW-weighted AQI.
3. Returns `(aqi_value, is_covered, source_note)`.

**Coverage flag:** a point is "covered" when ≥ 2 stations lie within 50 km.

**Fallback:** when AQI cannot be fetched, `FALLBACK_AQI = 100` is used and a
warning is added to the route's `warnings` list.

**Exposure formula:**
```
time_per_segment_h = duration_s / n_segments / 3600
exposure_i         = AQI_i × time_per_segment_h
total_exposure     = Σ exposure_i              (unit: AQI·hours)
```

**Route comparison — `compare_routes`**

Runs `analyse_route` on each of up to `MAX_ROUTES = 3` routes, then sorts by
`total_exposure` ascending. The first entry is marked `is_recommended=True`.

### 2.3 API Endpoint (`api/route.py`)

```
POST /api/route/pollution-estimate
```

| Field | Type | Required | Description |
|---|---|---|---|
| `from_lat` | float | ✓ | Origin latitude (-90 to 90) |
| `from_lon` | float | ✓ | Origin longitude (-180 to 180) |
| `to_lat` | float | ✓ | Destination latitude |
| `to_lon` | float | ✓ | Destination longitude |
| `from_label` | string | — | Display name for origin |
| `to_label` | string | — | Display name for destination |

**Response** (`RouteResponse`):

```json
{
  "from_lat": 17.6868,
  "from_lon": 83.2185,
  "to_lat": 17.7214,
  "to_lon": 83.2245,
  "from_label": "Steel Plant Flyover",
  "to_label": "Visakhapatnam Airport",
  "routes": [ { "label": "Route 1", "segments": [...], "avg_aqi": 75.0,
                "total_exposure": 31.25, "uncovered_pct": 0.0, ... } ],
  "comparison": [ { "label": "Route 1", "distance_km": 15.0,
                    "duration_min": 25.0, "avg_aqi": 75.0,
                    "total_exposure": 31.25, "is_recommended": true, ... } ],
  "recommended_label": "Route 1",
  "recommended_reason": "Route 1 has the lowest estimated pollution exposure..."
}
```

**Error cases:**
| Condition | HTTP status |
|---|---|
| Origin == destination (within 1e-5 degrees) | 422 |
| TomTom returns no routes | 404 |
| TomTom API key missing or API error | 503 |
| Analysis internal failure | 503 |

---

## 3. Spatial Interpolation

AQI values come from monitoring stations, not from every road coordinate. IDW
fills the gaps:

```
AQI_estimate = Σ(wᵢ · AQI_i) / Σ(wᵢ)   where wᵢ = 1 / dᵢ²
```

Stations beyond 100 km are ignored. If a station is within 0.05 km (effectively
at the query point) its value is returned directly. The IDW result carries an
`is_covered` flag; segments marked uncovered still receive an estimate, but
contribute to `uncovered_pct` and may trigger a route-level warning.

---

## 4. Test Results

### 4.1 Unit tests (`tests/test_route_pollution.py`) — 17 tests, all pass

| Test | Verifies |
|---|---|
| `test_haversine_same_point_is_zero` | Zero distance for identical coordinates |
| `test_haversine_delhi_to_mumbai_approx` | ~1150 km between Delhi and Mumbai |
| `test_returns_correct_count` | Waypoint sampler returns exactly N points |
| `test_single_waypoint_returns_one_sample` | Degenerate input handled |
| `test_fractions_between_0_and_1` | Sample fractions within valid range |
| `test_samples_cover_full_route` | First/last samples in first/last fifth |
| `test_returns_correct_number_of_segments` | analyse_route produces 10 segments |
| `test_avg_aqi_is_correct` | Avg AQI equals mocked station value |
| `test_total_exposure_equals_aqi_times_duration` | 80 AQI × 1 h = 80 AQI·hours |
| `test_fallback_aqi_used_when_unavailable` | Fallback = 100 when no data |
| `test_warnings_added_when_uncovered` | Warnings list non-empty |
| `test_all_segments_have_required_keys` | Schema completeness |
| `test_returns_comparison_list` | compare_routes returns N entries |
| `test_recommended_label_is_lowest_exposure` | Shorter duration → recommended |
| `test_single_route_still_works` | Single route returns graceful message |
| `test_raises_on_empty_input` | ValueError on empty list |
| `test_is_recommended_flag_correct` | Exactly one `is_recommended=True` |

### 4.2 Scenario tests (`tests/test_route_pollution_scenarios.py`) — 31 tests, all pass

| Scenario | Route | AQI | Duration | Computed Exposure | Result |
|---|---|---|---|---|---|
| 1 — Visakhapatnam city → airport | 15 km urban | 75 | 25 min | **31.25 AQI·h** | ✓ covered, no warnings |
| 2 — Delhi CP → Noida | 25 km metro | 180 | 45 min | **135 AQI·h** | ✓ exposure > 100 |
| 3 — Mumbai Bandra → Navi Mumbai | 30 km coastal | 95 | 50 min | **79.2 AQI·h** | ✓ even time distribution |
| 4 — Hyderabad Hitech City → Secunderabad | 20 km IT corridor | 110 | 35 min | **64.2 AQI·h** | ✓ all segment keys present |
| 5 — Bengaluru MG Road → Electronic City | 35 km traffic | 140 | 75 min | **175 AQI·h** | ✓ faster alt. route recommended |
| 6 — Same origin and destination | 0 km | 80 | 1 min | **1.33 AQI·h** | ✓ minimal exposure |
| 7 — Partial coverage | mixed | 85 | 30 min | varies | ✓ uncovered_pct in [0,100] |
| 8 — Three-route comparison | three alts | 80 | 60/30/45 min | 80/40/60 | ✓ ranked ascending, Route 2 recommended |
| 9 — All segments uncovered | — | fallback | 30 min | **50 AQI·h** | ✓ FALLBACK_AQI=100, warnings present |
| 10 — Minimal geometry (2 waypoints) | 5 km | 60 | 10 min | **10 AQI·h** | ✓ 2 segments produced |
| 11 — Alternating AQI (150/50) | — | avg ≈ 100 | 60 min | ≈ 100 AQI·h | ✓ average in [80, 120] |

### 4.3 Full suite results

```
tests/test_route_pollution.py          17 passed
tests/test_route_pollution_scenarios.py 31 passed
Total route-related tests: 48 passed, 0 failed
```

The one failure in the broader suite (`test_database_connections`) is an
InfluxDB connectivity issue unrelated to Day 4 work.

---

## 5. Edge-Case Handling

| Situation | Behaviour |
|---|---|
| TomTom key absent | `ExternalAPIError` → HTTP 503 |
| No routes returned | HTTP 404 |
| AQI fetch fails for a segment | `FALLBACK_AQI = 100` used; warning added |
| > 50 % segments uncovered | Route-level warning added |
| Single-waypoint route | Returns one sample at that point |
| Origin == destination | HTTP 422 |
| Empty route list | `ValueError` from `compare_routes` |
| Only one route available | `is_recommended=True` on that route; reason notes no comparison possible |

---

## 6. Configuration

| Variable | Purpose | Default |
|---|---|---|
| `TOMTOM_API_KEY` | TomTom Routing API key | — (required) |
| `WAQI_TOKEN` | WAQI live AQI data | — (required for coverage) |
| `OPENAQ_KEY` | OpenAQ station data | — (optional, improves coverage) |
| `SEGMENTS_PER_ROUTE` | Sample points per route | `10` |
| `FALLBACK_AQI` | AQI when data unavailable | `100` |
| `MAX_ROUTES` | Routes analysed per request | `3` |

---

## 7. Limitations and Notes

- **Exposure unit (AQI·hours)** is dimensionless and meaningful only for
  comparison between routes in the same request. It is not an absolute health
  metric.
- **IDW over short urban routes** may extrapolate from stations several
  kilometres away. The `uncovered_pct` field signals when this is the case.
- **Traffic-aware AQI** is not modelled — the service uses current station
  readings, not predictions adjusted for time-of-day traffic patterns.
- **Departure time** is accepted as a display label only; the routing client
  does not currently pass it to TomTom's time-dependent routing.
- **Walking and cycling** modes are not yet enabled; `travelMode=car` is used.

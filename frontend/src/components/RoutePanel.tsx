import { useState } from "react";
import { estimateRoutePollution } from "../services/api";
import type { AnalysedRoute, RouteResponse, RouteSummary } from "../services/api";
import { Polyline, CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";
import SectionCard from "./SectionCard";
import StatCard from "./StatCard";

// ── AQI helpers ────────────────────────────────────────────────────────────

function aqiColor(aqi: number | null | undefined): string {
  if (aqi == null) return "var(--muted)";
  if (aqi <= 50)  return "#22c55e";
  if (aqi <= 100) return "#eab308";
  if (aqi <= 150) return "#f97316";
  if (aqi <= 200) return "#ef4444";
  if (aqi <= 300) return "#a855f7";
  return "#7f1d1d";
}

function aqiLabel(aqi: number | null | undefined): string {
  if (aqi == null) return "No data";
  if (aqi <= 50)  return "Good";
  if (aqi <= 100) return "Moderate";
  if (aqi <= 150) return "Unhealthy for Sensitive Groups";
  if (aqi <= 200) return "Unhealthy";
  if (aqi <= 300) return "Very Unhealthy";
  return "Hazardous";
}

// ── Route map ─────────────────────────────────────────────────────────────

interface RouteMapProps {
  routes: AnalysedRoute[];
  fromLat: number;
  fromLon: number;
  toLat: number;
  toLon: number;
  fromLabel: string;
  toLabel: string;
}

const ROUTE_COLORS = ["#22c55e", "#eab308", "#ef4444"];

// Rank colour: 0=green(best), 1=yellow, 2=red(worst)
function rankColor(index: number): string {
  return ROUTE_COLORS[index] ?? "#059669";
}

function RouteMap({ routes, fromLat, fromLon, toLat, toLon, fromLabel, toLabel }: RouteMapProps) {
  const centerLat = (fromLat + toLat) / 2;
  const centerLon = (fromLon + toLon) / 2;

  return (
    <div style={{ marginBottom: 12 }}>
      <div style={{ height: 380, borderRadius: 12, overflow: "hidden" }}>
        <MapContainer
          center={[centerLat, centerLon]}
          zoom={12}
          scrollWheelZoom={false}
          style={{ height: "100%", width: "100%" }}
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />

          {routes.map((route, ri) => (
            <Polyline
              key={route.label}
              positions={route.waypoints.map((w) => [w.lat, w.lon])}
              pathOptions={{ color: ROUTE_COLORS[ri % ROUTE_COLORS.length], weight: 4, opacity: 0.8 }}
            />
          ))}

          {routes.map((route) =>
            route.segments.map((seg) => (
              <CircleMarker
                key={`${route.label}-seg-${seg.segment_index}`}
                center={[seg.lat, seg.lon]}
                radius={6}
                pathOptions={{
                  color: "var(--text)",
                  fillColor: aqiColor(seg.estimated_aqi),
                  fillOpacity: 0.9,
                  weight: 1,
                }}
              >
                <Popup>
                  <strong>{route.label} — Stop {seg.segment_index}</strong>
                  <p>Air Quality: <strong>{seg.estimated_aqi.toFixed(0)}</strong> — {aqiLabel(seg.estimated_aqi)}</p>
                  <p>Time here: {Math.round(seg.time_seconds / 60)} min</p>
                  <p>Monitoring: {seg.is_covered ? "✅ Good coverage" : "⚠️ Limited coverage"}</p>
                </Popup>
              </CircleMarker>
            ))
          )}

          <CircleMarker
            center={[fromLat, fromLon]}
            radius={10}
            pathOptions={{ color: "var(--text)", fillColor: "#059669", fillOpacity: 1 }}
          >
            <Popup><strong>🔵 {fromLabel || "Origin"}</strong></Popup>
          </CircleMarker>

          <CircleMarker
            center={[toLat, toLon]}
            radius={10}
            pathOptions={{ color: "var(--text)", fillColor: "#34d399", fillOpacity: 1 }}
          >
            <Popup><strong>🔵 {toLabel || "Destination"}</strong></Popup>
          </CircleMarker>
        </MapContainer>
      </div>

      {/* Legend */}
      <div style={{ display: "flex", flexWrap: "wrap", gap: 10, marginTop: 8, fontSize: "0.76rem", color: "var(--muted)" }}>
        <strong style={{ color: "var(--text)", alignSelf: "center" }}>Routes:</strong>
        {[
          { label: "Best (lowest pollution)",  color: "#22c55e" },
          { label: "2nd",                      color: "#eab308" },
          { label: "3rd (most polluted)",      color: "#ef4444" },
        ].map((e) => (
          <span key={e.label} style={{ display: "flex", alignItems: "center", gap: 4 }}>
            <span style={{ width: 28, height: 4, borderRadius: 2, backgroundColor: e.color, display: "inline-block" }} />
            {e.label}
          </span>
        ))}
        <span style={{ marginLeft: 8, alignSelf: "center" }}><strong style={{ color: "var(--text)" }}>Dots:</strong></span>
        {[
          { label: "Good",        color: "#22c55e" },
          { label: "Moderate",    color: "#eab308" },
          { label: "Sensitive",   color: "#f97316" },
          { label: "Unhealthy",   color: "#ef4444" },
          { label: "Very Unhealthy", color: "#a855f7" },
          { label: "Hazardous",   color: "#7f1d1d" },
        ].map((e) => (
          <span key={e.label} style={{ display: "flex", alignItems: "center", gap: 4 }}>
            <span style={{ width: 10, height: 10, borderRadius: "50%", backgroundColor: e.color, display: "inline-block" }} />
            {e.label}
          </span>
        ))}
      </div>

      <p className="placeholder" style={{ marginTop: 6, fontSize: "0.78rem" }}>
        🔵 Origin · 🔵 Destination
      </p>
    </div>
  );
}
// ── Place input with suggestions ───────────────────────────────────────────

const PLACE_SUGGESTIONS: string[] = [
  // Visakhapatnam
  "Visakhapatnam Airport",
  "Visakhapatnam Railway Station",
  "RK Beach, Visakhapatnam",
  "Steel Plant, Visakhapatnam",
  "MVP Colony, Visakhapatnam",
  "Gajuwaka, Visakhapatnam",
  "Rushikonda Beach, Visakhapatnam",
  "Dwaraka Nagar, Visakhapatnam",
  "Bheemunipatnam, Visakhapatnam",
  "VUDA Park, Visakhapatnam",
  // Delhi
  "Connaught Place, New Delhi",
  "Indira Gandhi International Airport, Delhi",
  "New Delhi Railway Station",
  "India Gate, New Delhi",
  "Sector 18, Noida",
  "Dwarka, New Delhi",
  "Rohini, New Delhi",
  "Lajpat Nagar, New Delhi",
  // Mumbai
  "Bandra West, Mumbai",
  "Chhatrapati Shivaji Maharaj International Airport, Mumbai",
  "Mumbai Central Railway Station",
  "Vashi, Navi Mumbai",
  "Andheri, Mumbai",
  "Thane, Maharashtra",
  "Powai, Mumbai",
  "Dadar, Mumbai",
  // Hyderabad
  "Hitech City, Hyderabad",
  "Secunderabad Railway Station",
  "Rajiv Gandhi International Airport, Hyderabad",
  "Banjara Hills, Hyderabad",
  "Charminar, Hyderabad",
  "Gachibowli, Hyderabad",
  "KPHB Colony, Hyderabad",
  // Bengaluru
  "MG Road, Bengaluru",
  "Electronic City, Bengaluru",
  "Kempegowda International Airport, Bengaluru",
  "Whitefield, Bengaluru",
  "Koramangala, Bengaluru",
  "Indiranagar, Bengaluru",
  "Yeshwanthpur, Bengaluru",
  // Chennai
  "Chennai Central Railway Station",
  "Chennai International Airport",
  "Anna Nagar, Chennai",
  "T Nagar, Chennai",
  "Velachery, Chennai",
  "Tambaram, Chennai",
  // Kolkata
  "Howrah Railway Station, Kolkata",
  "Netaji Subhas Chandra Bose International Airport, Kolkata",
  "Park Street, Kolkata",
  "Salt Lake City, Kolkata",
  "Dum Dum, Kolkata",
];

const QUICK_PAIRS = [
  { label: "Vizag City → Airport",         from: "RK Beach, Visakhapatnam",           to: "Visakhapatnam Airport" },
  { label: "Railway Stn → Rushikonda",      from: "Visakhapatnam Railway Station",      to: "Rushikonda, Visakhapatnam" },
  { label: "Delhi CP → Noida",              from: "Connaught Place, New Delhi",         to: "Sector 18, Noida" },
  { label: "Mumbai Bandra → Navi Mumbai",   from: "Bandra West, Mumbai",               to: "Vashi, Navi Mumbai" },
  { label: "Bengaluru MG Rd → Elec City",  from: "MG Road, Bengaluru",                to: "Electronic City, Bengaluru" },
];

interface PlaceInputProps {
  value: string;
  onChange: (v: string) => void;
  placeholder: string;
  id: string;
}

function PlaceInput({ value, onChange, placeholder, id }: PlaceInputProps) {
  const [showSuggestions, setShowSuggestions] = useState(false);
  const filtered = value.length > 1
    ? PLACE_SUGGESTIONS.filter((s) =>
        s.toLowerCase().includes(value.toLowerCase())
      ).slice(0, 6)
    : [];

  return (
    <div style={{ position: "relative" }}>
      <input
        id={id}
        className="select"
        style={{ width: "100%" }}
        placeholder={placeholder}
        value={value}
        onChange={(e) => { onChange(e.target.value); setShowSuggestions(true); }}
        onFocus={() => setShowSuggestions(true)}
        onBlur={() => setTimeout(() => setShowSuggestions(false), 150)}
        autoComplete="off"
      />
      {showSuggestions && filtered.length > 0 && (
        <div style={{
          position: "absolute",
          top: "100%",
          left: 0,
          right: 0,
          zIndex: 1000,
          background: "var(--white)",
          border: "1px solid #bfdbfe",
          borderRadius: 8,
          boxShadow: "0 4px 14px rgba(26,86,219,0.12)",
          marginTop: 2,
        }}>
          {filtered.map((s) => (
            <div
              key={s}
              onMouseDown={() => { onChange(s); setShowSuggestions(false); }}
              style={{
                padding: "9px 14px",
                cursor: "pointer",
                fontSize: "0.88rem",
                borderBottom: "1px solid #eff6ff",
                color: "var(--text)",
              }}
              onMouseEnter={(e) => (e.currentTarget.style.background = "var(--bg)")}
              onMouseLeave={(e) => (e.currentTarget.style.background = "transparent")}
            >
              📍 {s}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ── Main panel ─────────────────────────────────────────────────────────────

export default function RoutePanel() {
  const [fromPlace, setFromPlace] = useState("");
  const [toPlace, setToPlace]     = useState("");

  const [result, setResult]   = useState<RouteResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError]     = useState<string | null>(null);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    if (!fromPlace.trim() || !toPlace.trim()) {
      setError("Please enter both origin and destination.");
      return;
    }
    if (fromPlace.trim().toLowerCase() === toPlace.trim().toLowerCase()) {
      setError("Origin and destination cannot be the same.");
      return;
    }

    setLoading(true);
    setError(null);
    setResult(null);

    estimateRoutePollution({
      from_place: fromPlace.trim(),
      to_place: toPlace.trim(),
    })
      .then((res) => setResult(res.data))
      .catch((err: unknown) => {
        const detail =
          typeof err === "object" && err !== null && "response" in err
            ? (err as { response?: { data?: { detail?: string } } }).response?.data?.detail
            : undefined;
        setError(detail || (err instanceof Error ? err.message : "Route estimation failed"));
      })
      .finally(() => setLoading(false));
  }

  function applyQuickPair(from: string, to: string) {
    setFromPlace(from);
    setToPlace(to);
    setResult(null);
    setError(null);
  }

  return (
    <div>
      <p className="subtitle">
        Type any place name to find the cleanest route between two locations.
      </p>

      {/* Input form */}
      <form onSubmit={handleSubmit} style={{ marginBottom: 20 }}>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16, marginBottom: 14 }}>
          <div>
            <label htmlFor="from-place" style={{ display: "block", marginBottom: 6, fontSize: "0.88rem", fontWeight: 600 }}>
              🟢 From (Origin)
            </label>
            <PlaceInput
              id="from-place"
              value={fromPlace}
              onChange={setFromPlace}
              placeholder="e.g. Visakhapatnam Railway Station"
            />
          </div>

          <div>
            <label htmlFor="to-place" style={{ display: "block", marginBottom: 6, fontSize: "0.88rem", fontWeight: 600 }}>
              🔴 To (Destination)
            </label>
            <PlaceInput
              id="to-place"
              value={toPlace}
              onChange={setToPlace}
              placeholder="e.g. Visakhapatnam Airport"
            />
          </div>
        </div>

        {/* Quick-fill pairs */}
        <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 14 }}>
          <span style={{ fontSize: "0.76rem", color: "var(--muted)", alignSelf: "center" }}>Quick fill:</span>
          {QUICK_PAIRS.map((pair) => (
            <button
              key={pair.label}
              type="button"
              className="btn btn-ghost"
              style={{ fontSize: "0.76rem", padding: "4px 10px" }}
              onClick={() => applyQuickPair(pair.from, pair.to)}
            >
              {pair.label}
            </button>
          ))}
        </div>

        <button
          type="submit"
          className="btn btn-ghost"
          disabled={loading}
          style={{ minWidth: 200 }}
        >
          {loading ? "⏳ Estimating pollution…" : "🛣️ Estimate Route Pollution"}
        </button>

        {loading && (
          <p className="status-line" style={{ marginTop: 10 }}>
            Finding routes and checking air quality along each one — usually takes 10–20 seconds…
          </p>
        )}
      </form>

      {error && <div className="error-box">⚠️ {error}</div>}

      {/* Results */}
      {result && (
        <>
          {/* Journey header */}
          <div style={{ marginBottom: 14, fontSize: "0.9rem", color: "var(--muted)" }}>
            <strong style={{ color: "var(--text)" }}>{result.from_label || "Origin"}</strong>
            {" → "}
            <strong style={{ color: "var(--text)" }}>{result.to_label || "Destination"}</strong>
          </div>

          {/* Recommendation banner */}
          <div style={{
            padding: "12px 16px",
            marginBottom: 16,
            borderRadius: 8,
            backgroundColor: "var(--bg)",
            border: "1px solid #1a56db",
          }}>
            <strong style={{ color: "var(--text)" }}>✅ Recommended: {result.recommended_label}</strong>
            <p style={{ margin: "6px 0 0", fontSize: "0.88rem", color: "var(--muted)" }}>
              {result.recommended_reason}
            </p>
          </div>

          {/* Map */}
          <RouteMap
            routes={result.routes}
            fromLat={result.from_lat}
            fromLon={result.from_lon}
            toLat={result.to_lat}
            toLon={result.to_lon}
            fromLabel={result.from_label || ""}
            toLabel={result.to_label || ""}
          />

          {/* Per-route stat cards */}
          <div className="stats">
            {result.comparison.map((r: RouteSummary, idx: number) => (
              <StatCard
                key={r.label}
                icon={idx === 0 ? "✅" : idx === 1 ? "🟡" : "🔴"}
                title={r.label + (idx === 0 ? " — Best Route" : idx === 1 ? " — 2nd" : " — 3rd")}
                value={r.avg_aqi != null ? `AQI ${r.avg_aqi.toFixed(0)}` : "—"}
                sub={`${r.distance_km} km · ${r.duration_min} min · Pollution score: ${r.total_exposure.toFixed(1)}`}
                accent={rankColor(idx)}
              />
            ))}
          </div>

          {/* Comparison table */}
          <SectionCard id="route-comparison-table" title="Route Comparison" icon="📋" accent="#059669">
            <table>
              <thead>
                <tr>
                  <th>Route</th>
                  <th>Distance</th>
                  <th>Duration</th>
                  <th>Avg Air Quality</th>
                  <th>Pollution Score</th>
                  <th>Recommended</th>
                </tr>
              </thead>
              <tbody>
                {result.comparison.map((r: RouteSummary, idx: number) => {
                  const rc = rankColor(idx);
                  const label = idx === 0 ? "✅ Best" : idx === 1 ? "🟡 2nd" : "🔴 3rd";
                  return (
                  <tr key={r.label} style={{ background: `${rc}18` }}>
                    <td>
                      <strong style={{ color: rc }}>{r.label}</strong>
                    </td>
                    <td>{r.distance_km} km</td>
                    <td>{r.duration_min} min</td>
                    <td>
                      <span style={{ color: aqiColor(r.avg_aqi), fontWeight: 700 }}>
                        {r.avg_aqi?.toFixed(0) ?? "—"}
                      </span>
                      <br />
                      <span style={{ fontSize: "0.75rem", color: "var(--muted)" }}>
                        {aqiLabel(r.avg_aqi)}
                      </span>
                    </td>
                    <td>{r.total_exposure.toFixed(1)}</td>
                    <td style={{ color: rc, fontWeight: 700 }}>{label}</td>
                  </tr>
                  );
                })}
              </tbody>
            </table>

            {result.comparison.some((r) => r.warnings.length > 0) && (
              <div style={{ marginTop: 10 }}>
                {result.comparison
                  .filter((r) => r.warnings.length > 0)
                  .map((r) => (
                    <p key={r.label} className="status-line">
                      ⚠️ {r.label}: {r.warnings.join(" · ")}
                    </p>
                  ))}
              </div>
            )}
          </SectionCard>

          <p className="status-line" style={{ marginTop: 8 }}>
            A lower pollution score means cleaner air along the route.
            These are estimates to help you compare routes — the cleanest option is highlighted.
          </p>
        </>
      )}
    </div>
  );
}




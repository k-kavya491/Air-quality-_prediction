import { useEffect, useState } from "react";
import BarChart from "../components/BarChart";
import CategoryBreakdown from "../components/CategoryBreakdown";
import InterpolationPanel from "../components/InterpolationPanel";
import LocationPanel from "../components/LocationPanel";
import PredictionsTable from "../components/PredictionsTable";
import RoutePanel from "../components/RoutePanel";
import SectionCard from "../components/SectionCard";
import StatCard from "../components/StatCard";

import { getCities, getOverview, getCurrentEnvironmentalData } from "../services/api";
import type { City, EnvironmentalData } from "../services/api";
import { colorFor } from "../utils/aqi";

// Returns the right AQI colour for a numeric AQI value
function aqiColor(aqi: number | null | undefined): string {
  if (aqi == null) return "#1a56db";
  if (aqi <= 50)  return "#22c55e";
  if (aqi <= 100) return "#eab308";
  if (aqi <= 150) return "#f97316";
  if (aqi <= 200) return "#ef4444";
  if (aqi <= 300) return "#a855f7";
  return "#7f1d1d";
}

// ── Types ──────────────────────────────────────────────────────────────────

interface Station {
  uid: string;
  name: string;
  aqi: number;
  category: string;
}

interface DashboardStats {
  active_stations: number;
  alerts_now: number;
  alert_threshold: number;
  severe_now: number;
  avg_aqi: number;
  avg_category: string;
}

interface CategoryBreakdownItem {
  category: string;
  count: number;
}

interface DashboardData {
  city_label: string;
  updated_at: string;
  is_fallback: boolean;
  stats: DashboardStats;
  stations: Station[];
  category_breakdown: CategoryBreakdownItem[];
  warnings?: string[];
}

// Fallback city coordinates while cities API loads
const LAT_FALLBACK: Record<string, number> = {
  delhi: 28.6139, mumbai: 19.0760, chennai: 13.0827,
  bengaluru: 12.9716, kolkata: 22.5726, hyderabad: 17.3850,
  visakhapatnam: 17.6868,
};
const LON_FALLBACK: Record<string, number> = {
  delhi: 77.2090, mumbai: 72.8777, chennai: 80.2707,
  bengaluru: 77.5946, kolkata: 88.3639, hyderabad: 78.4867,
  visakhapatnam: 83.2185,
};

function extractDetail(err: unknown): string {
  if (typeof err === "object" && err !== null) {
    const detail = (err as { response?: { data?: { detail?: string } } })
      .response?.data?.detail;
    if (detail) return detail;
    if (err instanceof Error) return err.message;
  }
  return "Could not load data.";
}

// ── Dashboard ──────────────────────────────────────────────────────────────

export default function Dashboard() {
  const [cities, setCities] = useState<City[]>([]);
  const [city, setCity] = useState("visakhapatnam");
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [envData, setEnvData] = useState<EnvironmentalData | null>(null);
  const [envLoading, setEnvLoading] = useState(false);
  const [envError, setEnvError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  // Load city list once
  useEffect(() => {
    let cancelled = false;
    getCities()
      .then((res) => { if (!cancelled) setCities(res.data); })
      .catch(() => { /* cities fall back to dropdown default */ });
    return () => { cancelled = true; };
  }, []);

  // Load AQI overview whenever city or refresh changes
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    getOverview(city)
      .then((res) => { if (!cancelled) setData(res.data as DashboardData); })
      .catch((err: unknown) => {
        if (!cancelled) { setData(null); setError(extractDetail(err)); }
      })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [city, refreshKey]);

  // Resolve selected city coordinates
  const selectedCity = cities.find((c) => c.key === city);
  const lat = selectedCity?.latitude ?? LAT_FALLBACK[city] ?? 28.6139;
  const lon = selectedCity?.longitude ?? LON_FALLBACK[city] ?? 77.2090;

  // Load environmental data (weather + traffic + pollutants)
  useEffect(() => {
    let cancelled = false;
    setEnvLoading(true);
    setEnvError(null);
    getCurrentEnvironmentalData(lat, lon)
      .then((res) => { if (!cancelled) { setEnvData(res.data); setEnvError(null); } })
      .catch((err: unknown) => {
        if (!cancelled) { setEnvData(null); setEnvError(extractDetail(err)); }
      })
      .finally(() => { if (!cancelled) setEnvLoading(false); });
    return () => { cancelled = true; };
  }, [lat, lon, refreshKey]);

  const stats = data?.stats;
  const weather = envData?.weather;
  const traffic = envData?.traffic;

  const chartData = (data?.stations ?? []).slice(0, 12).map((s) => ({
    key: s.uid,
    label: s.name.split(",")[0].slice(0, 14),
    fullLabel: s.name,
    value: s.aqi,
    color: colorFor(s.category),
  }));

  return (
    <div>

      {/* ── Header toolbar ── */}
      <div className="toolbar">
        <div>
          <h1 id="overview" className="page-title">🌍 Air Quality Dashboard</h1>
          <p className="subtitle">
            Real-time AQI monitoring
            {data ? ` · updated ${new Date(data.updated_at).toLocaleTimeString()}` : ""}
          </p>
        </div>
        <div className="toolbar-controls">
          <select
            className="select"
            value={city}
            onChange={(e) => setCity(e.target.value)}
          >
            {cities.length === 0 && <option value={city}>{city}</option>}
            {cities.map((c) => (
              <option key={c.key} value={c.key}>{c.label}</option>
            ))}
          </select>
          <button className="btn btn-ghost" onClick={() => setRefreshKey((k) => k + 1)}>
            🔄 Refresh
          </button>
        </div>
      </div>

      {/* ── Status messages ── */}
      {loading && <p className="status-line">Loading air quality data…</p>}
      {error && <div className="error-box">⚠️ {error}</div>}
      {data?.is_fallback && (
        <div className="error-box">
          ⚠️ No stations in {data.city_label} are reporting right now.
          Values shown are from the nearest live station.
        </div>
      )}

      {/* ── Summary stat cards ── */}
      <div className="stats">
        <StatCard
          icon="📡"
          title="Monitoring Stations"
          value={stats ? stats.active_stations : "—"}
          sub={data
            ? data.is_fallback ? "Showing nearest available station" : `Reporting in ${data.city_label}`
            : "Loading…"}
          accent="#1a56db"
        />
        <StatCard
          icon="🚨"
          title="High Pollution Alerts"
          value={stats ? stats.alerts_now : "—"}
          sub={stats
            ? `${stats.alerts_now} station${stats.alerts_now !== 1 ? "s" : ""} with unhealthy air · ${stats.severe_now} very unhealthy`
            : "Loading…"}
          accent={stats && stats.alerts_now > 0 ? "#ef4444" : "#1a56db"}
        />
        <StatCard
          icon="🌫️"
          title="Average Air Quality"
          value={stats ? stats.avg_aqi : "—"}
          sub={stats ? stats.avg_category : "Loading…"}
          accent={stats ? colorFor(stats.avg_category) : "#1a56db"}
        />
        <StatCard
          icon="🔮"
          title="Next Hour Forecast"
          value={stats ? `${stats.avg_aqi}` : "—"}
          sub="Based on current readings"
          accent={stats ? colorFor(stats.avg_category) : "#1a56db"}
        />
      </div>

      {/* ── AQI charts ── */}
      <div className="charts">
        <SectionCard id="stations" title="Air Quality by Station" icon="📊" accent="#1a56db">
          {chartData.length > 0
            ? <BarChart data={chartData} />
            : <p className="placeholder">No station readings available right now.</p>}
        </SectionCard>
        <SectionCard id="categories" title="Air Quality Breakdown" icon="" accent="#1a56db">
          {data
            ? <CategoryBreakdown breakdown={data.category_breakdown} />
            : <p className="placeholder">No data yet.</p>}
        </SectionCard>
      </div>

      {data?.warnings && data.warnings.length > 0 && (
        <p className="status-line">ℹ️ {data.warnings.join(" · ")}</p>
      )}

      {/* ── Weather ── */}
      <SectionCard id="weather" title="Current Weather" icon="🌤️" accent="#1a56db">
        <p className="subtitle">Conditions near the selected city</p>
        {envLoading && <p className="placeholder">Loading weather data…</p>}
        {envError && <p className="error-box">{envError}</p>}
        {!envLoading && weather && (
          <div className="stats">
            <StatCard icon="🌡️" title="Temperature"
              value={weather.temperature_c != null ? `${weather.temperature_c} °C` : "N/A"}
              sub={weather.condition || "Current temperature"}
              accent={weather.temperature_c != null
                ? weather.temperature_c >= 40 ? "#ef4444"
                : weather.temperature_c >= 35 ? "#f97316"
                : weather.temperature_c >= 25 ? "#eab308"
                : "#22c55e"
                : "#1a56db"} />
            <StatCard icon="💧" title="Humidity"
              value={weather.humidity_percent != null ? `${weather.humidity_percent}%` : "N/A"}
              sub="Relative humidity"
              accent={weather.humidity_percent != null
                ? weather.humidity_percent >= 85 ? "#ef4444"
                : weather.humidity_percent >= 70 ? "#eab308"
                : "#22c55e"
                : "#1a56db"} />
            <StatCard icon="💨" title="Wind Speed"
              value={weather.wind_speed_mps != null ? `${weather.wind_speed_mps} m/s` : "N/A"}
              sub="Current wind speed" accent="#1a56db" />
            <StatCard icon="🌡️" title="Feels Like"
              value={weather.feels_like_c != null ? `${weather.feels_like_c} °C` : "N/A"}
              sub="Feels-like temperature"
              accent={weather.feels_like_c != null
                ? weather.feels_like_c >= 40 ? "#ef4444"
                : weather.feels_like_c >= 35 ? "#f97316"
                : weather.feels_like_c >= 25 ? "#eab308"
                : "#22c55e"
                : "#1a56db"} />
            <StatCard icon="🌧️" title="Rainfall"
              value={weather.rainfall_mm != null ? `${weather.rainfall_mm} mm` : "N/A"}
              sub={weather.rainfall_period ? `Period: ${weather.rainfall_period}` : "Rainfall"}
              accent="#1a56db" />
          </div>
        )}
        {!envLoading && !weather && !envError && (
          <p className="placeholder">Weather information is currently unavailable.</p>
        )}
      </SectionCard>

      {/* ── Pollutants ── */}
      <SectionCard id="pollutants" title="Pollution Levels" icon="🧪" accent="#1a56db">
        <p className="subtitle">Latest readings near the selected city</p>
        {envLoading && <p className="placeholder">Loading pollutant data…</p>}
        {envError && <p className="error-box">{envError}</p>}
        {!envLoading && !envError && (
          <div className="stats">
            {[
              { key: "pm25", title: "PM2.5",
                thresholds: [12, 35, 55, 150, 250] },
              { key: "pm10", title: "PM10",
                thresholds: [54, 154, 254, 354, 424] },
              { key: "no2",  title: "NO₂",
                thresholds: [53, 100, 360, 649, 1249] },
              { key: "o3",   title: "O₃",
                thresholds: [54, 70, 85, 105, 200] },
              { key: "co",   title: "CO",
                thresholds: [4, 9, 12, 15, 30] },
            ].map((item) => {
              const p = envData?.air_quality?.pollutants?.find(
                (m) => m.parameter.toLowerCase() === item.key
              );
              const unit = p?.unit?.replace(/Âµ/g, "µ").replace(/Â³/g, "³");
              const v = p?.value ?? null;
              const accent = v == null ? "#1a56db"
                : v <= item.thresholds[0] ? "#22c55e"
                : v <= item.thresholds[1] ? "#eab308"
                : v <= item.thresholds[2] ? "#f97316"
                : v <= item.thresholds[3] ? "#ef4444"
                : v <= item.thresholds[4] ? "#a855f7"
                : "#7f1d1d";
              return (
                <StatCard
                  key={item.key}
                  icon="🧪"
                  title={item.title}
                  value={v != null ? `${v} ${unit ?? ""}`.trim() : "N/A"}
                  sub={p?.source ? "Measured nearby" : "Not available"}
                  accent={accent}
                />
              );
            })}
          </div>
        )}
      </SectionCard>

      {/* ── Traffic ── */}
      <SectionCard id="traffic" title="Current Traffic" icon="🚦" accent="#1a56db">
        <p className="subtitle">Road conditions near the selected city</p>
        {envLoading && <p className="placeholder">Loading traffic data…</p>}
        {envError && <p className="error-box">{envError}</p>}
        {!envLoading && traffic && (
          <div className="stats">
            <StatCard icon="🚗" title="Current Speed"
              value={traffic.current_speed_kmh != null ? `${traffic.current_speed_kmh} km/h` : "—"}
              sub="Current road speed"
              accent={traffic.current_speed_kmh != null && traffic.free_flow_speed_kmh != null
                ? traffic.current_speed_kmh >= traffic.free_flow_speed_kmh * 0.8 ? "#22c55e"
                : traffic.current_speed_kmh >= traffic.free_flow_speed_kmh * 0.5 ? "#eab308"
                : "#ef4444"
                : "#1a56db"} />
            <StatCard icon="🛣️" title="Free Flow Speed"
              value={traffic.free_flow_speed_kmh != null ? `${traffic.free_flow_speed_kmh} km/h` : "—"}
              sub="Speed without congestion" accent="#22c55e" />
            <StatCard icon="⏱️" title="Travel Time"
              value={traffic.current_travel_time_seconds != null
                ? `${Math.round(traffic.current_travel_time_seconds / 60)} min` : "—"}
              sub="Current estimated travel time" accent="#1a56db" />
            <StatCard icon="🚧" title="Road Status"
              value={traffic.road_closed === true ? "Closed" : traffic.road_closed === false ? "Open" : "Unknown"}
              sub="Reported road condition"
              accent={traffic.road_closed === true ? "#ef4444" : "#22c55e"} />
          </div>
        )}
        {!envLoading && !traffic && !envError && (
          <p className="placeholder">Traffic information is currently unavailable.</p>
        )}
      </SectionCard>

      {envData?.warnings && envData.warnings.length > 0 && (
        <p className="status-line">ℹ️ {envData.warnings.join(" · ")}</p>
      )}

      {/* ── Location ── */}
      <SectionCard id="location" title="Your Location" icon="📍" accent="#1a56db">
        <LocationPanel />
      </SectionCard>

      {/* ── Air Quality Map ── */}
      <SectionCard id="interpolation" title="Air Quality Near You" icon="🗺️" accent="#1a56db">
        <InterpolationPanel latitude={lat} longitude={lon} cityKey={city} />
      </SectionCard>

      {/* ── Route Planner ── */}
      <SectionCard id="route" title="Route Pollution Planner" icon="🛣️" accent="#1a56db">
        <RoutePanel />
      </SectionCard>

      {/* ── Forecast ── */}
      <SectionCard id="predictions" title="Air Quality Forecast" icon="🔮" accent="#1a56db">
        <PredictionsTable city={city} />
      </SectionCard>

    </div>
  );
}

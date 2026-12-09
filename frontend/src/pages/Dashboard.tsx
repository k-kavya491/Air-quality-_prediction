import { useEffect, useState } from "react";
import BarChart from "../components/BarChart";
import CategoryBreakdown from "../components/CategoryBreakdown";
import InterpolationPanel from "../components/InterpolationPanel";
import LocationPanel from "../components/LocationPanel";
import PredictionsTable from "../components/PredictionsTable";
import SectionCard from "../components/SectionCard";
import StatCard from "../components/StatCard";
import AQITrendChart from "../components/AQITrendChart";

import { getCities, getOverview, getCurrentEnvironmentalData } from "../services/api";
import type { City, EnvironmentalData } from "../services/api";
import { colorFor } from "../utils/aqi";

// ── Types ──────────────────────────────────────────────────────────────────

interface Station { uid: string; name: string; aqi: number; category: string; }

interface DashboardStats {
  active_stations: number; alerts_now: number; alert_threshold: number;
  severe_now: number; avg_aqi: number; avg_category: string;
}

interface DashboardData {
  city_label: string; updated_at: string; is_fallback: boolean;
  stats: DashboardStats; stations: Station[];
  category_breakdown: { category: string; count: number }[];
  warnings?: string[];
}

const LAT_FALLBACK: Record<string, number> = {
  delhi: 28.6139, mumbai: 19.0760, chennai: 13.0827,
  bengaluru: 12.9716, kolkata: 22.5726, hyderabad: 17.3850, visakhapatnam: 17.6868,
};
const LON_FALLBACK: Record<string, number> = {
  delhi: 77.2090, mumbai: 72.8777, chennai: 80.2707,
  bengaluru: 77.5946, kolkata: 88.3639, hyderabad: 78.4867, visakhapatnam: 83.2185,
};

function aqiColor(aqi: number | null | undefined): string {
  if (aqi == null) return "#059669";
  if (aqi <= 50)  return "#22c55e";
  if (aqi <= 100) return "#eab308";
  if (aqi <= 150) return "#f97316";
  if (aqi <= 200) return "#ef4444";
  if (aqi <= 300) return "#a855f7";
  return "#7f1d1d";
}

function aqiCategory(aqi: number | null | undefined): string {
  if (aqi == null) return "—";
  if (aqi <= 50)  return "Good";
  if (aqi <= 100) return "Moderate";
  if (aqi <= 150) return "Sensitive";
  if (aqi <= 200) return "Unhealthy";
  if (aqi <= 300) return "Very Unhealthy";
  return "Hazardous";
}

function pollutantColor(key: string, value: number | null): string {
  if (value == null) return "#6b7280";
  const thresholds: Record<string, number[]> = {
    pm25: [12, 35, 55, 150, 250], pm10: [54, 154, 254, 354, 424],
    no2: [53, 100, 360, 649, 1249], o3: [54, 70, 85, 105, 200],
    co: [4, 9, 12, 15, 30],
  };
  const t = thresholds[key] ?? [50, 100, 150, 200, 300];
  if (value <= t[0]) return "#22c55e";
  if (value <= t[1]) return "#eab308";
  if (value <= t[2]) return "#f97316";
  if (value <= t[3]) return "#ef4444";
  if (value <= t[4]) return "#a855f7";
  return "#7f1d1d";
}

function extractDetail(err: unknown): string {
  if (typeof err === "object" && err !== null) {
    const d = (err as { response?: { data?: { detail?: string } } }).response?.data?.detail;
    if (d) return d;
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
  const [trendHours, setTrendHours] = useState(24);

  useEffect(() => {
    getCities().then((r) => setCities(r.data)).catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true); setError(null);
    getOverview(city)
      .then((r) => setData(r.data as DashboardData))
      .catch((e: unknown) => { setData(null); setError(extractDetail(e)); })
      .finally(() => setLoading(false));
  }, [city, refreshKey]);

  const selectedCity = cities.find((c) => c.key === city);
  const lat = selectedCity?.latitude ?? LAT_FALLBACK[city] ?? 17.6868;
  const lon = selectedCity?.longitude ?? LON_FALLBACK[city] ?? 83.2185;

  useEffect(() => {
    setEnvLoading(true); setEnvError(null);
    getCurrentEnvironmentalData(lat, lon)
      .then((r) => { setEnvData(r.data); setEnvError(null); })
      .catch((e: unknown) => { setEnvData(null); setEnvError(extractDetail(e)); })
      .finally(() => setEnvLoading(false));
  }, [lat, lon, refreshKey]);

  const stats = data?.stats;
  const weather = envData?.weather;
  const traffic = envData?.traffic;

  const chartData = (data?.stations ?? []).slice(0, 10).map((s) => ({
    key: s.uid,
    label: s.name.split(",")[0].slice(0, 12),
    fullLabel: s.name,
    value: s.aqi,
    color: colorFor(s.category),
  }));

  return (
    <div>
      {/* ── Top toolbar ── */}
      <div className="toolbar">
        <div>
          <h1 className="page-title">Air Quality Dashboard</h1>
          <p className="subtitle">
            {data ? `Updated ${new Date(data.updated_at).toLocaleTimeString()} · ${data.city_label}` : "Loading…"}
          </p>
        </div>
        <div className="toolbar-controls">
          <select className="select" value={city} onChange={(e) => setCity(e.target.value)}>
            {cities.length === 0 && <option value={city}>{city}</option>}
            {cities.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
          </select>
          <button className="btn btn-ghost btn-sm" onClick={() => setRefreshKey((k) => k + 1)}>
            🔄 Refresh
          </button>
        </div>
      </div>

      {error && <div className="error-box">⚠️ {error}</div>}
      {data?.is_fallback && (
        <div className="error-box">
          ⚠️ No local stations reporting — showing nearest available station.
        </div>
      )}

      {/* ── Top 4 stat cards ── */}
      <div className="stats">
        <StatCard
          icon="💨"
          title="Air Quality Index"
          value={stats ? stats.avg_aqi : "—"}
          sub=""
          accent={stats ? colorFor(stats.avg_category) : "#059669"}
          badge={stats ? aqiCategory(stats.avg_aqi) : undefined}
          badgeColor={stats ? colorFor(stats.avg_category) : undefined}
        />
        <StatCard
          icon="🌡️"
          title="Temperature"
          value={weather?.temperature_c != null ? `${weather.temperature_c} °C` : "—"}
          sub={weather?.condition ?? "Current temperature"}
          accent={weather?.temperature_c != null
            ? weather.temperature_c >= 35 ? "#ef4444" : weather.temperature_c >= 25 ? "#eab308" : "#22c55e"
            : "#059669"}
        />
        <StatCard
          icon="💧"
          title="Humidity"
          value={weather?.humidity_percent != null ? `${weather.humidity_percent}%` : "—"}
          sub="Relative humidity"
          accent={weather?.humidity_percent != null
            ? weather.humidity_percent >= 85 ? "#ef4444" : weather.humidity_percent >= 70 ? "#eab308" : "#22c55e"
            : "#059669"}
        />
        <StatCard
          icon="🌬️"
          title="Wind Speed"
          value={weather?.wind_speed_mps != null ? `${weather.wind_speed_mps} m/s` : "—"}
          sub="Current wind speed"
          accent="#059669"
        />
      </div>

      {/* ── Map + Pollutants row ── */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 380px", gap: 16 }}>

        {/* Map / location */}
        <SectionCard
          id="location"
          title="My Location"
          icon="📍"
          accent="#059669"
          action={<a href="#" className="card-link">View Full Map →</a>}
        >
          <LocationPanel />
        </SectionCard>

        {/* Pollutants */}
        <SectionCard
          id="pollutants"
          title="Pollutants"
          icon="🌿"
          accent="#059669"
          action={<a href="#interpolation" className="card-link">View Details →</a>}
        >
          {envLoading && <p className="placeholder">Loading…</p>}
          {!envLoading && (
            <div className="pollutant-grid">
              {[
                { key: "pm25", label: "PM2.5", icon: "💨", thresholds: [12,35,55,150,250] },
                { key: "pm10", label: "PM10",  icon: "🌫️", thresholds: [54,154,254,354,424] },
                { key: "no2",  label: "NO₂",   icon: "🏭", thresholds: [53,100,360,649,1249] },
                { key: "o3",   label: "O₃",    icon: "☀️", thresholds: [54,70,85,105,200] },
                { key: "co",   label: "CO",    icon: "🚗", thresholds: [4,9,12,15,30] },
                { key: "so2",  label: "SO₂",   icon: "🏗️", thresholds: [35,75,185,304,604] },
              ].map((item) => {
                const p = envData?.air_quality?.pollutants?.find(
                  (m) => m.parameter.toLowerCase() === item.key
                );
                const unit = p?.unit?.replace(/Âµ/g, "µ").replace(/Â³/g, "³");
                const val = p?.value ?? null;
                const color = pollutantColor(item.key, val);
                const cat = val == null ? "—"
                  : val <= item.thresholds[0] ? "Good"
                  : val <= item.thresholds[1] ? "Moderate"
                  : val <= item.thresholds[2] ? "Sensitive"
                  : val <= item.thresholds[3] ? "Unhealthy"
                  : "Very Unhealthy";
                return (
                  <div key={item.key} className="pollutant-cell">
                    <div className="pollutant-label">
                      <span>{item.icon}</span> {item.label}
                    </div>
                    <div className="pollutant-value" style={{ color }}>
                      {val != null ? `${val} ${unit ?? ""}`.trim() : "N/A"}
                    </div>
                    <span style={{
                      fontSize: 10, fontWeight: 700,
                      padding: "1px 7px", borderRadius: 999,
                      background: color + "22", color,
                    }}>
                      {cat}
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </SectionCard>
      </div>

      {/* ── Traffic + Weather row ── */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>

        {/* Traffic */}
        <SectionCard
          id="traffic"
          title="Traffic"
          icon="🚗"
          accent="#059669"
          action={<a href="#" className="card-link">View Details →</a>}
        >
          {envLoading && <p className="placeholder">Loading…</p>}
          {!envLoading && traffic ? (
            <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
              {[
                { icon: "🚗", label: "Current Speed",   value: traffic.current_speed_kmh != null ? `${traffic.current_speed_kmh} km/h` : "—", color: traffic.current_speed_kmh != null && traffic.free_flow_speed_kmh != null ? traffic.current_speed_kmh >= traffic.free_flow_speed_kmh * 0.8 ? "#22c55e" : "#ef4444" : "#6b7280" },
                { icon: "🛣️", label: "Free Flow Speed", value: traffic.free_flow_speed_kmh != null ? `${traffic.free_flow_speed_kmh} km/h` : "—", color: "#059669" },
                { icon: "⏱️", label: "Travel Time",     value: traffic.current_travel_time_seconds != null ? `${Math.round(traffic.current_travel_time_seconds / 60)} min` : "—", color: "#6b7280" },
              ].map((item) => (
                <div key={item.label} style={{ flex: "1 1 100px", background: "var(--bg)", borderRadius: 8, padding: "10px 12px", border: "1px solid var(--border)" }}>
                  <div style={{ fontSize: 11, color: "var(--muted)", fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.5px" }}>
                    {item.icon} {item.label}
                  </div>
                  <div style={{ fontSize: 20, fontWeight: 700, color: item.color, marginTop: 4 }}>
                    {item.value}
                  </div>
                </div>
              ))}
            </div>
          ) : !envLoading && (
            <p className="placeholder">Traffic data unavailable.</p>
          )}
        </SectionCard>

        {/* Weather */}
        <SectionCard
          id="weather"
          title="Weather"
          icon="🌤️"
          accent="#059669"
          action={<a href="#" className="card-link">View Details →</a>}
        >
          {envLoading && <p className="placeholder">Loading…</p>}
          {!envLoading && weather ? (
            <div style={{ display: "flex", alignItems: "center", gap: 20, flexWrap: "wrap" }}>
              <div>
                <div style={{ fontSize: 36, fontWeight: 700, color: weather.temperature_c != null && weather.temperature_c >= 35 ? "#ef4444" : "#eab308" }}>
                  {weather.temperature_c != null ? `${weather.temperature_c} °C` : "—"}
                </div>
                <div style={{ fontSize: 13, color: "var(--muted)", marginTop: 2 }}>
                  {weather.condition ?? "—"}
                </div>
              </div>
              <div style={{ display: "flex", gap: 20, flexWrap: "wrap" }}>
                <div>
                  <div style={{ fontSize: 11, color: "var(--muted)", fontWeight: 600, textTransform: "uppercase" }}>💧 Humidity</div>
                  <div style={{ fontSize: 16, fontWeight: 700, color: "#059669" }}>
                    {weather.humidity_percent != null ? `${weather.humidity_percent}%` : "—"}
                  </div>
                </div>
                <div>
                  <div style={{ fontSize: 11, color: "var(--muted)", fontWeight: 600, textTransform: "uppercase" }}>🌬️ Wind</div>
                  <div style={{ fontSize: 16, fontWeight: 700, color: "#059669" }}>
                    {weather.wind_speed_mps != null ? `${weather.wind_speed_mps} m/s` : "—"}
                  </div>
                </div>
              </div>
            </div>
          ) : !envLoading && (
            <p className="placeholder">Weather data unavailable.</p>
          )}
          {envError && <p className="status-line">{envError}</p>}
        </SectionCard>
      </div>

      {/* ── AQI Trend chart ── */}
      <SectionCard id="trend" title="Air Quality Trend" icon="📈" accent="#059669"
        action={
          <div style={{ display: "flex", gap: 6 }}>
            {[24, 48, 168].map((h) => (
              <button
                key={h}
                className={`btn btn-sm ${trendHours === h ? "" : "btn-ghost"}`}
                style={{ padding: "4px 12px", fontSize: 12 }}
                onClick={() => setTrendHours(h)}
              >
                {h === 24 ? "24h" : h === 48 ? "7 Days" : "30 Days"}
              </button>
            ))}
          </div>
        }
      >
        <AQITrendChart cityKey={city} hours={trendHours} />
      </SectionCard>

      {/* ── Air Quality by Station + Category ── */}
      <div className="charts">
        <SectionCard id="stations" title="Air Quality by Station" icon="📊" accent="#059669">
          {chartData.length > 0
            ? <BarChart data={chartData} />
            : <p className="placeholder">No station data available.</p>}
        </SectionCard>
        <SectionCard id="categories" title="Air Quality Breakdown" accent="#059669">
          {data
            ? <CategoryBreakdown breakdown={data.category_breakdown} />
            : <p className="placeholder">No data yet.</p>}
        </SectionCard>
      </div>

      {/* ── Air Quality Map ── */}
      <SectionCard id="interpolation" title="Air Quality Map" icon="🗺️" accent="#059669">
        <InterpolationPanel latitude={lat} longitude={lon} cityKey={city} />
      </SectionCard>

      {/* ── Forecast ── */}
      <SectionCard id="predictions" title="Air Quality Forecast" icon="🔮" accent="#059669">
        <PredictionsTable city={city} />
      </SectionCard>

      {/* Warnings */}
      {data?.warnings && data.warnings.length > 0 && (
        <p className="status-line">ℹ️ {data.warnings.join(" · ")}</p>
      )}
      {envData?.warnings && envData.warnings.length > 0 && (
        <p className="status-line">ℹ️ {envData.warnings.join(" · ")}</p>
      )}

    </div>
  );
}

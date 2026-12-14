import { useEffect, useState, useRef } from "react";
import BarChart from "../components/BarChart";
import CategoryBreakdown from "../components/CategoryBreakdown";
import LocationPanel from "../components/LocationPanel";
import SectionCard from "../components/SectionCard";
import StatCard from "../components/StatCard";
import AQITrendChart from "../components/AQITrendChart";
import Weather24TrendChart from "../components/Weather24TrendChart";

import { getCities, getOverview, getCurrentEnvironmentalData } from "../services/api";
import type { City, EnvironmentalData } from "../services/api";
import { colorFor } from "../utils/aqi";
import { useAppContext } from "../services/appContext";
import { loadSettings } from "../services/settings";

// ── Helpers ────────────────────────────────────────────────────────────────

function toF(c: number): number { return Math.round(c * 9 / 5 + 32); }
function fmtTemp(c: number | null | undefined, unit: string): string {
  if (c == null) return "—";
  return unit === "fahrenheit" ? `${toF(c)} °F` : `${c} °C`;
}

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

const LAT: Record<string, number> = {
  delhi: 28.6139, mumbai: 19.0760, chennai: 13.0827,
  bengaluru: 12.9716, kolkata: 22.5726, hyderabad: 17.3850, visakhapatnam: 17.6868,
};
const LON: Record<string, number> = {
  delhi: 77.2090, mumbai: 72.8777, chennai: 80.2707,
  bengaluru: 77.5946, kolkata: 88.3639, hyderabad: 78.4867, visakhapatnam: 83.2185,
};

function pollutantColor(key: string, value: number | null): string {
  if (value == null) return "var(--muted)";
  const t: Record<string, number[]> = {
    pm25: [12,35,55,150,250], pm10: [54,154,254,354,424],
    no2: [53,100,360,649,1249], o3: [54,70,85,105,200], co: [4,9,12,15,30],
  };
  const thresholds = t[key] ?? [50,100,150,200,300];
  if (value <= thresholds[0]) return "#22c55e";
  if (value <= thresholds[1]) return "#eab308";
  if (value <= thresholds[2]) return "#f97316";
  if (value <= thresholds[3]) return "#ef4444";
  if (value <= thresholds[4]) return "#a855f7";
  return "#7f1d1d";
}

// ── Dashboard ──────────────────────────────────────────────────────────────

export default function Dashboard() {
  const { selectedCity: city, setSelectedCity: setCity } = useAppContext();
  const [cities, setCities] = useState<City[]>([]);
  const [data, setData]       = useState<DashboardData | null>(null);
  const [envData, setEnvData] = useState<EnvironmentalData | null>(null);
  const [loading, setLoading] = useState(true);
  const [envLoading, setEnvLoading] = useState(false);
  const [refreshTick, setRefreshTick] = useState(0);
  const refreshInterval = loadSettings().autoRefreshInterval * 1000;
  const tempUnit = loadSettings().tempUnit;

  // Abort controller ref to cancel in-flight requests on city change
  const abortRef = useRef<AbortController | null>(null);

  // Load cities once
  useEffect(() => {
    getCities().then((r) => setCities(r.data)).catch(() => {});
  }, []);

  // Load all data in PARALLEL when city changes
  useEffect(() => {
    // Cancel any previous in-flight requests
    abortRef.current?.abort();
    abortRef.current = new AbortController();

    setLoading(true);
    setEnvLoading(true);

    const selectedCityObj = cities.find((c) => c.key === city);
    const lat = selectedCityObj?.latitude ?? LAT[city] ?? 17.6868;
    const lon = selectedCityObj?.longitude ?? LON[city] ?? 83.2185;

    // Fire ALL requests simultaneously
    Promise.allSettled([
      getOverview(city),
      getCurrentEnvironmentalData(lat, lon),
    ]).then(([overviewRes, envRes]) => {
      if (overviewRes.status === "fulfilled") {
        setData(overviewRes.value.data as DashboardData);
      }
      setLoading(false);

      if (envRes.status === "fulfilled") {
        setEnvData(envRes.value.data);
      }
      setEnvLoading(false);
    });
  }, [city, cities, refreshTick]);

  // Auto-refresh
  useEffect(() => {
    if (!refreshInterval) return;
    const id = setInterval(() => {
      setRefreshTick((tick) => tick + 1);
    }, refreshInterval);
    return () => clearInterval(id);
  }, [city, refreshInterval]);

  const stats   = data?.stats;
  const weather = envData?.weather;
  const traffic = envData?.traffic;

  const selectedCityObj = cities.find((c) => c.key === city);
  const lat = selectedCityObj?.latitude ?? LAT[city] ?? 17.6868;
  const lon = selectedCityObj?.longitude ?? LON[city] ?? 83.2185;

  const chartData = (data?.stations ?? []).slice(0, 10).map((s) => ({
    key: s.uid,
    label: s.name.split(",")[0].slice(0, 12),
    fullLabel: s.name,
    value: s.aqi,
    color: colorFor(s.category),
  }));

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>

      {/* ── Toolbar ── */}
      <div className="toolbar">
        <div>
          <p className="subtitle">
            {data ? `Updated ${new Date(data.updated_at).toLocaleTimeString()} · ${data.city_label}` : "Loading…"}
          </p>
        </div>
        <div className="toolbar-controls">
          <select className="select" value={city} onChange={(e) => setCity(e.target.value)}>
            {cities.length === 0 && <option value={city}>{city}</option>}
            {cities.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
          </select>
          <button className="btn btn-ghost btn-sm" onClick={() => setRefreshTick((tick) => tick + 1)}>
            🔄
          </button>
        </div>
      </div>

      {/* ── 4 stat cards ── */}
      <div className="stats">
        {/* AQI — sub shows category, no duplicate badge */}
        <StatCard icon="💨" title="Air Quality Index"
          value={loading ? "…" : (stats?.avg_aqi ?? "—")}
          sub={stats ? stats.avg_category : ""}
          accent={stats ? colorFor(stats.avg_category) : "#059669"}
        />
        {/* Temperature — respects tempUnit from Settings */}
        <StatCard icon="🌡️" title="Temperature"
          value={envLoading ? "…" : fmtTemp(weather?.temperature_c ?? null, tempUnit)}
          sub={weather?.condition ?? ""}
          accent={weather?.temperature_c != null
            ? weather.temperature_c >= 35 ? "#ef4444" : weather.temperature_c >= 25 ? "#eab308" : "#22c55e"
            : "#059669"}
        />
        <StatCard icon="💧" title="Humidity"
          value={envLoading ? "…" : weather?.humidity_percent != null ? `${weather.humidity_percent}%` : "—"}
          sub="Relative humidity"
          accent={weather?.humidity_percent != null
            ? weather.humidity_percent >= 85 ? "#ef4444" : weather.humidity_percent >= 70 ? "#eab308" : "#22c55e"
            : "#059669"}
        />
        <StatCard icon="🌬️" title="Wind Speed"
          value={envLoading ? "…" : weather?.wind_speed_mps != null ? `${weather.wind_speed_mps} m/s` : "—"}
          sub="Current wind speed"
          accent="#059669"
        />
      </div>

      {/* ── Map + Pollutants ── */}
      <div className="dashboard-row-2col" style={{ display: "grid", gridTemplateColumns: "1fr 380px", gap: 20 }}>

        <SectionCard id="location" title="My Location" icon="📍" accent="#059669">
          <LocationPanel />
        </SectionCard>

        <SectionCard id="pollutants" title="Pollutants" icon="🌿" accent="#059669">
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
                    <div className="pollutant-label">{item.icon} {item.label}</div>
                    <div className="pollutant-value">
                      {val != null ? `${val} ${unit ?? ""}`.trim() : "N/A"}
                    </div>
                    <span style={{ fontSize: 10, fontWeight: 700, padding: "1px 7px", borderRadius: 999, background: color + "22", color }}>
                      {cat}
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </SectionCard>
      </div>

      {/* ── Weather & Traffic ── */}
      <div id="weather" className="dashboard-row-2col" style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>

        <SectionCard title="Traffic" icon="🚗" accent="#059669">
          {envLoading && <p className="placeholder">Loading…</p>}
          {!envLoading && traffic ? (
            <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
              {[
                { icon: "🚗", label: "Current Speed",
                  value: traffic.current_speed_kmh != null ? `${traffic.current_speed_kmh} km/h` : "—",
                  color: traffic.current_speed_kmh != null && traffic.free_flow_speed_kmh != null
                    ? traffic.current_speed_kmh >= traffic.free_flow_speed_kmh * 0.8 ? "#22c55e" : "#ef4444"
                    : "var(--muted)" },
                { icon: "🛣️", label: "Free Flow", value: traffic.free_flow_speed_kmh != null ? `${traffic.free_flow_speed_kmh} km/h` : "—", color: "#22c55e" },
                { icon: "⏱️", label: "Travel Time", value: traffic.current_travel_time_seconds != null ? `${Math.round(traffic.current_travel_time_seconds / 60)} min` : "—", color: "var(--muted)" },
              ].map((item) => (
                <div key={item.label} style={{ flex: "1 1 90px", background: "var(--bg)", borderRadius: 8, padding: "10px 12px", border: "1.5px solid #064e3b" }}>
                  <div style={{ fontSize: 11, color: item.color, fontWeight: 600, textTransform: "uppercase" }}>{item.icon} {item.label}</div>
                  <div style={{ fontSize: 20, fontWeight: 700, marginTop: 4 }}>{item.value}</div>
                </div>
              ))}
            </div>
          ) : !envLoading && <p className="placeholder">Traffic data unavailable.</p>}
        </SectionCard>

        <SectionCard title="Weather" icon="🌤️" accent="#059669">
          {envLoading && <p className="placeholder">Loading…</p>}
          {!envLoading && weather ? (
            <div style={{ display: "flex", alignItems: "center", gap: 20, flexWrap: "wrap" }}>
              <div>
                <div style={{ fontSize: 36, fontWeight: 700 }}>{fmtTemp(weather.temperature_c, tempUnit)}</div>
                <div style={{ fontSize: 13, marginTop: 2, fontWeight: 500,
                  color: weather.temperature_c != null
                    ? weather.temperature_c >= 35 ? "#ef4444" : weather.temperature_c >= 25 ? "#eab308" : "#22c55e"
                    : "var(--muted)" }}>
                  {weather.condition ?? "—"}
                </div>
              </div>
              <div style={{ display: "flex", gap: 20 }}>
                <div>
                  <div style={{ fontSize: 11, fontWeight: 600, textTransform: "uppercase",
                    color: weather.humidity_percent != null
                      ? weather.humidity_percent >= 85 ? "#ef4444" : weather.humidity_percent >= 70 ? "#eab308" : "#22c55e"
                      : "var(--muted)" }}>💧 Humidity</div>
                  <div style={{ fontSize: 16, fontWeight: 700 }}>{weather.humidity_percent != null ? `${weather.humidity_percent}%` : "—"}</div>
                </div>
                <div>
                  <div style={{ fontSize: 11, color: "#059669", fontWeight: 600, textTransform: "uppercase" }}>🌬️ Wind</div>
                  <div style={{ fontSize: 16, fontWeight: 700 }}>{weather.wind_speed_mps != null ? `${weather.wind_speed_mps} m/s` : "—"}</div>
                </div>
              </div>
            </div>
          ) : !envLoading && <p className="placeholder">Weather data unavailable.</p>}
        </SectionCard>
      </div>

      {/* ── Charts ── */}
      <div className="charts">
        <SectionCard id="stations" title="Air Quality by Station" icon="📊" accent="#059669">
          {loading
            ? <p className="placeholder">Loading…</p>
            : chartData.length > 0
              ? <BarChart data={chartData} />
              : <p className="placeholder">No station data.</p>}
        </SectionCard>
        <SectionCard id="categories" title="Air Quality Breakdown" accent="#059669">
          {data ? <CategoryBreakdown breakdown={data.category_breakdown} /> : <p className="placeholder">No data yet.</p>}
        </SectionCard>
      </div>

      <div className="charts" style={{ gridTemplateColumns: "1fr" }}>
        <SectionCard id="aqi-24h" title="AQI — Present & 24-hour Forecast" icon="📈" accent="#059669">
          <AQITrendChart cityKey={city} hours={24} />
        </SectionCard>
      </div>

      <div className="charts" style={{ gridTemplateColumns: "1fr" }}>
        <SectionCard id="weather-24h" title="Weather — Present & 24-hour Forecast" icon="🌤️" accent="#059669">
          <Weather24TrendChart cityKey={city} tempUnit={tempUnit} />
        </SectionCard>
      </div>

      {/* Warnings */}
      {data?.warnings?.map((w, i) => <p key={i} className="status-line">ℹ️ {w}</p>)}
      {envData?.warnings?.map((w, i) => <p key={i} className="status-line">ℹ️ {w}</p>)}

    </div>
  );
}

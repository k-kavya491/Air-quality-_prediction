/**
 * Milestone 3 — Smart Air Quality Dashboard
 *
 * Integrates:
 *   1. Smart Route Recommendation  — predicted AQI per segment, ranked routes
 *   2. Real-Time AQI Alerts        — threshold check, FCM push notifications
 *   3. AQI Overview                — current AQI, 1–24h forecast, trend chart,
 *                                    heatmap, route recommendations
 *
 * Technologies: React, Leaflet.js, Recharts, FastAPI, Firebase Cloud Messaging
 */

import { useEffect, useState } from "react";
import { getCities, getOverview, getCityForecast } from "../services/api";
import type { City, ForecastResponse } from "../services/api";
import { colorFor } from "../utils/aqi";
import SectionCard from "../components/SectionCard";
import StatCard from "../components/StatCard";
import AQITrendChart from "../components/AQITrendChart";
import AlertPanel from "../components/AlertPanel";
import RoutePanel from "../components/RoutePanel";
import InterpolationPanel from "../components/InterpolationPanel";
import PredictionsTable from "../components/PredictionsTable";
import PersonalisedAdvisory from "../components/PersonalisedAdvisory";
import { useAppContext } from "../services/appContext";

// ── Types ──────────────────────────────────────────────────────────────────

interface DashboardStats {
  active_stations: number;
  alerts_now: number;
  alert_threshold: number;
  severe_now: number;
  avg_aqi: number;
  avg_category: string;
}

interface DashboardData {
  city_label: string;
  updated_at: string;
  is_fallback: boolean;
  stats: DashboardStats;
  warnings?: string[];
}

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

function aqiColor(aqi: number | null | undefined): string {
  if (aqi == null) return "#059669";
  if (aqi <= 50)  return "#22c55e";
  if (aqi <= 100) return "#eab308";
  if (aqi <= 150) return "#f97316";
  if (aqi <= 200) return "#dc2626";
  if (aqi <= 300) return "#a855f7";
  return "#7f1d1d";
}

// ── Tab navigation ─────────────────────────────────────────────────────────

type Tab = "overview" | "alerts" | "routes" | "forecast";

const TABS: { key: Tab; label: string; icon: string }[] = [
  { key: "overview",  label: "AQI Overview",    icon: "🌍" },
  { key: "alerts",    label: "Live Alerts",      icon: "🚨" },
  { key: "routes",    label: "Route Planner",    icon: "🛣️" },
  { key: "forecast",  label: "Forecast",         icon: "🔮" },
];

// ── Main page ──────────────────────────────────────────────────────────────

export default function Milestone3() {
  const { selectedCity: contextCity, setSelectedCity } = useAppContext();
  const [cities, setCities] = useState<City[]>([]);
  const city = contextCity;
  const setCity = setSelectedCity;
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<Tab>("overview");
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [trendHours, setTrendHours] = useState(24);
  const [refreshKey, setRefreshKey] = useState(0);

  const userId = sessionStorage.getItem("airsenseUserId");
  const userIdNum = userId ? Number(userId) : null;

  const selectedCityObj = cities.find((c) => c.key === city);
  const lat = selectedCityObj?.latitude ?? LAT_FALLBACK[city] ?? 17.6868;
  const lon = selectedCityObj?.longitude ?? LON_FALLBACK[city] ?? 83.2185;

  // Load cities
  useEffect(() => {
    getCities().then((r) => setCities(r.data)).catch(() => {});
  }, []);

  // Load AQI overview
  useEffect(() => {
    setLoading(true);
    getOverview(city)
      .then((r) => setData(r.data as DashboardData))
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, [city, refreshKey]);

  // Load forecast
  useEffect(() => {
    getCityForecast(city).then((r) => setForecast(r.data)).catch(() => {});
  }, [city]);

  const stats = data?.stats;
  const nextHourGru = forecast?.forecasts?.[0]?.gru ?? null;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
      {/* ── Page header ── */}
      <div className="toolbar">
        <div>
          <h1 className="page-title">🚨 Alerts & Forecast</h1>
          <p className="subtitle">
            Live alerts · AQI trend · Route planner · 24-hour forecast
          </p>
        </div>
        <div className="toolbar-controls">
          <select className="select" value={city} onChange={(e) => setCity(e.target.value)}>
            {cities.length === 0 && <option value={city}>{city}</option>}
            {cities.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
          </select>
          <button className="btn btn-ghost" onClick={() => setRefreshKey((k) => k + 1)}>
            🔄 Refresh
          </button>
        </div>
      </div>

      {/* ── Summary stat cards ── */}
      {!loading && stats && (
        <div className="stats">
          <StatCard
            icon="🌫️"
            title="Current AQI"
            value={stats.avg_aqi}
            sub={stats.avg_category}
            accent={colorFor(stats.avg_category)}
          />
          <StatCard
            icon="🔮"
            title="Forecast +1h"
            value={nextHourGru != null ? Math.round(nextHourGru) : "—"}
            sub={nextHourGru != null
              ? forecast?.forecasts?.[0]?.health_advice?.category ?? "—"
              : "Loading…"}
            accent={aqiColor(nextHourGru)}
          />
          <StatCard
            icon="🚨"
            title="Active Alerts"
            value={stats.alerts_now}
            sub={`${stats.alerts_now} station${stats.alerts_now !== 1 ? "s" : ""} above threshold`}
            accent={stats.alerts_now > 0 ? "#dc2626" : "#22c55e"}
          />
          <StatCard
            icon="📡"
            title="Stations Reporting"
            value={stats.active_stations}
            sub={`in ${data?.city_label ?? city}`}
            accent="#059669"
          />
        </div>
      )}

      {/* ── Tab bar ── */}
      <div style={{
        display: "flex", gap: 4, marginBottom: 20, flexWrap: "wrap",
        borderBottom: "2px solid var(--border)", paddingBottom: 0,
      }}>
        {TABS.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            style={{
              padding: "10px 20px",
              border: "none", cursor: "pointer",
              background: "transparent",
              fontWeight: 600, fontSize: 14,
              color: activeTab === tab.key ? "#059669" : "var(--muted)",
              borderBottom: activeTab === tab.key ? "2px solid #059669" : "2px solid transparent",
              marginBottom: -2,
              borderRadius: "6px 6px 0 0",
              transition: "color 0.15s",
            }}
          >
            {tab.icon} {tab.label}
          </button>
        ))}
      </div>

      {/* ══════════════════ TAB: AQI Overview ══════════════════ */}
      {activeTab === "overview" && (
        <>
          {/* AQI Trend Chart */}
          <SectionCard id="trend" title="AQI History & Forecast" icon="📈" accent="#059669">
            <p className="subtitle">Historical air quality readings for {data?.city_label ?? city}</p>
            <div style={{ display: "flex", gap: 8, marginBottom: 12 }}>
              {[
                { h: 24,  label: "24h" },
                { h: 168, label: "7 Days" },
                { h: 720, label: "30 Days" },
              ].map(({ h, label }) => (
                <button
                  key={h}
                  className="btn btn-ghost"
                  style={{
                    fontSize: 12, padding: "4px 14px",
                    background: trendHours === h ? "#059669" : "transparent",
                    color: trendHours === h ? "#fff" : "var(--muted)",
                    borderColor: trendHours === h ? "#059669" : "var(--border)",
                  }}
                  onClick={() => setTrendHours(h)}
                >
                  {label}
                </button>
              ))}
            </div>
            <AQITrendChart cityKey={city} hours={trendHours} />
          </SectionCard>

          {/* Heatmap */}
          <SectionCard id="m3-map" title="Air Quality Map" icon="🗺️" accent="#059669">
            <InterpolationPanel latitude={lat} longitude={lon} cityKey={city} />
          </SectionCard>
        </>
      )}

      {/* ══════════════════ TAB: Live Alerts ══════════════════ */}
      {activeTab === "alerts" && (
        <>
          {/* Personalised Advisory */}
          <SectionCard id="m3-advisory" title="Personalised Health Advisory" icon="🩺" accent="#059669">
            <p className="subtitle">
              Recommendations based on your health profile and current AQI in {data?.city_label ?? city}.
            </p>
            <PersonalisedAdvisory
              aqi={stats?.avg_aqi ?? null}
              cityLabel={data?.city_label ?? city}
            />
          </SectionCard>

          {/* Real-time alert */}
          <SectionCard id="m3-alerts" title="Real-Time AQI Alert" icon="🚨" accent="#dc2626">
            <p className="subtitle">
              Alert triggers when AQI exceeds your personal threshold (set above or in My Profile).
              Push notifications require browser permission.
            </p>
            <AlertPanel
              lat={lat}
              lon={lon}
              userId={userIdNum}
              cityLabel={data?.city_label ?? city}
            />
          </SectionCard>

          {/* AQI category guide */}
          <SectionCard id="m3-guide" title="Air Quality Guide" icon="📋" accent="#059669">
            <table>
              <thead>
                <tr>
                  <th>AQI Range</th>
                  <th>Category</th>
                  <th>Outdoor Activity</th>
                  <th>Advice</th>
                </tr>
              </thead>
              <tbody>
                {[
                  { range: "0–50",   cat: "Good",           outdoor: "✅ Unrestricted", advice: "Enjoy outdoor activities freely.",              color: "#22c55e" },
                  { range: "51–100", cat: "Moderate",        outdoor: "🟡 Moderate",    advice: "Sensitive groups should take care.",            color: "#eab308" },
                  { range: "101–150",cat: "Sensitive Groups",outdoor: "🟠 Limit",       advice: "Wear a mask if you have asthma.",               color: "#f97316" },
                  { range: "151–200",cat: "Unhealthy",       outdoor: "🔴 Avoid",       advice: "Wear a mask. Limit time outside.",              color: "#dc2626" },
                  { range: "201–300",cat: "Very Unhealthy",  outdoor: "🔴 Avoid",       advice: "Stay indoors. Use N95 mask if going out.",      color: "#a855f7" },
                  { range: "301+",   cat: "Hazardous",       outdoor: "🔴 Avoid",       advice: "Stay indoors. Health emergency.",               color: "#7f1d1d" },
                ].map((row) => (
                  <tr key={row.range}>
                    <td><strong style={{ color: row.color }}>{row.range}</strong></td>
                    <td style={{ color: row.color, fontWeight: 600 }}>{row.cat}</td>
                    <td>{row.outdoor}</td>
                    <td style={{ fontSize: "0.88rem", color: "var(--muted)" }}>{row.advice}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </SectionCard>
        </>
      )}

      {/* ══════════════════ TAB: Route Planner ══════════════════ */}
      {activeTab === "routes" && (
        <SectionCard id="m3-routes" title="Smart Route Recommendation" icon="🛣️" accent="#059669">
          <p className="subtitle">
            Enter origin and destination. The system estimates AQI at 5 points along each
            route and recommends the cleanest option.
          </p>
          <RoutePanel />
        </SectionCard>
      )}

      {/* ══════════════════ TAB: Forecast ══════════════════ */}
      {activeTab === "forecast" && (
        <>
          <SectionCard id="m3-forecast" title="1–24 Hour AQI Forecast" icon="🔮" accent="#059669">
            <PredictionsTable city={city} />
          </SectionCard>

          <SectionCard id="m3-forecast-trend" title="AQI History & Forecast" icon="📈" accent="#059669"
            action={
              <div style={{ display: "flex", gap: 6 }}>
                {[
                  { h: 24,  label: "24h" },
                  { h: 168, label: "7 Days" },
                  { h: 720, label: "30 Days" },
                ].map(({ h, label }) => (
                  <button
                    key={h}
                    className="btn btn-ghost"
                    style={{
                      fontSize: 12, padding: "4px 14px",
                      background: trendHours === h ? "#059669" : "transparent",
                      color: trendHours === h ? "#fff" : "var(--muted)",
                      borderColor: trendHours === h ? "#059669" : "var(--border)",
                    }}
                    onClick={() => setTrendHours(h)}
                  >
                    {label}
                  </button>
                ))}
              </div>
            }
          >
            <AQITrendChart cityKey={city} hours={trendHours} />
          </SectionCard>
        </>
      )}
    </div>
  );
}




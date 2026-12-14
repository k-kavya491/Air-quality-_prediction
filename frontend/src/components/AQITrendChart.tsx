/**
 * AQI Trend Chart — Past + Future combined
 *
 * Shows:
 *   ——————  Solid line   = past AQI readings (historical/live)
 *   - - - -  Dashed line  = future forecast (+1h, +3h, +6h, +24h from LSTM/GRU)
 *
 * Both lines share the same x-axis timeline so users can see
 * "where we came from → where we are → where we're going"
 */

import { useEffect, useState } from "react";
import {
  ComposedChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ReferenceLine, ResponsiveContainer, ReferenceLine as RefLine,
} from "recharts";
import { getCityTrend, getCityForecast } from "../services/api";

interface ChartPoint {
  time: string;
  timestamp?: string;
  past?: number;      // solid line — historical AQI
  forecast?: number;  // dashed line — predicted AQI
  isForecast?: boolean;
}

interface AQITrendChartProps {
  cityKey: string;
  hours?: number;
  forecastOnly?: boolean;
}

function interpolateHourlyForecast(
  forecasts: { horizon_hours: number; forecast_timestamp?: string; gru: number; persistence: number }[],
  lastPastTimestamp: Date | null,
  historyHours: number = 24,
): { time: string; timestamp: string; forecast: number; isForecast: boolean }[] {
  if (!forecasts.length) return [];

  const anchors = forecasts
    .map((f) => ({
      hour: f.horizon_hours,
      value: f.gru ?? f.persistence,
      timestamp: f.forecast_timestamp ? new Date(f.forecast_timestamp) : null,
    }))
    .filter((f) => Number.isFinite(f.value))
    .sort((a, b) => a.hour - b.hour);

  if (!anchors.length) return [];

  const now = lastPastTimestamp && !Number.isNaN(lastPastTimestamp.getTime())
    ? lastPastTimestamp
    : new Date();

  return Array.from({ length: 24 }, (_, index) => {
    const hour = index + 1;
    const before = [...anchors].reverse().find((a) => a.hour <= hour) ?? anchors[0];
    const after = anchors.find((a) => a.hour >= hour) ?? anchors[anchors.length - 1];

    let value: number;
    if (before.hour === after.hour) {
      value = before.value;
    } else {
      const ratio = (hour - before.hour) / (after.hour - before.hour);
      value = before.value + (after.value - before.value) * ratio;
    }

    const anchorTimestamp = before.timestamp ?? after.timestamp;
    const date = anchorTimestamp
      ? new Date(now.getTime() + hour * 60 * 60 * 1000)
      : new Date(now.getTime() + hour * 60 * 60 * 1000);

    return {
      time: historyHours > 24
        ? date.toLocaleString([], { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" })
        : date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      timestamp: date.toISOString(),
      forecast: Math.round(value),
      isForecast: true,
    };
  });
}

function aqiColor(aqi: number | undefined): string {
  if (!aqi) return "#059669";
  if (aqi <= 50)  return "#22c55e";
  if (aqi <= 100) return "#eab308";
  if (aqi <= 150) return "#f97316";
  if (aqi <= 200) return "#ef4444";
  if (aqi <= 300) return "#a855f7";
  return "#7f1d1d";
}

function aqiCategory(aqi: number): string {
  if (aqi <= 50)  return "Good";
  if (aqi <= 100) return "Moderate";
  if (aqi <= 150) return "Sensitive";
  if (aqi <= 200) return "Unhealthy";
  if (aqi <= 300) return "Very Unhealthy";
  return "Hazardous";
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function CustomTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null;
  const past     = payload.find((p: { name: string }) => p.name === "Past AQI")?.value;
  const forecast = payload.find((p: { name: string }) => p.name === "Forecast AQI")?.value;
  const aqi = past ?? forecast;

  return (
    <div style={{
      background: "var(--white)", border: "1.5px solid #064e3b",
      borderRadius: 8, padding: "8px 12px", fontSize: 13,
      boxShadow: "0 4px 12px rgba(0,0,0,0.1)",
    }}>
      <p style={{ margin: 0, color: "var(--muted)", fontSize: 11 }}>{label}</p>
      {past != null && (
        <p style={{ margin: "4px 0 0", fontWeight: 700, color: aqiColor(past), fontSize: 15 }}>
          Past AQI: {past}
        </p>
      )}
      {forecast != null && (
        <p style={{ margin: "4px 0 0", fontWeight: 700, color: aqiColor(forecast), fontSize: 15 }}>
          Forecast: {forecast} <span style={{ fontSize: 11, fontWeight: 400 }}>({aqiCategory(forecast)})</span>
        </p>
      )}
      {aqi != null && <p style={{ margin: "2px 0 0", color: "var(--muted)", fontSize: 11 }}>{aqiCategory(aqi)}</p>}
    </div>
  );
}

export default function AQITrendChart({
  cityKey,
  hours = 24,
  forecastOnly = false,
}: AQITrendChartProps) {
  const [chartData, setChartData] = useState<ChartPoint[]>([]);
  const [source, setSource]       = useState<string>("");
  const [loading, setLoading]     = useState(true);
  const [nowLabel, setNowLabel]   = useState<string>("");

  useEffect(() => {
    let cancelled = false;
    setLoading(true);

    // Fetch forecast only for the Forecast tab; overview fetches past + forecast.
    const requests = forecastOnly
      ? [Promise.resolve(null), getCityForecast(cityKey)]
      : [getCityTrend(cityKey, hours), getCityForecast(cityKey)];

    Promise.allSettled(requests).then(([trendRes, forecastRes]) => {
      if (cancelled) return;

      // ── Past data ────────────────────────────────────────────────
      const pastPoints: ChartPoint[] = [];
      if (!forecastOnly && trendRes?.status === "fulfilled") {
        const raw = trendRes.value.data.data ?? [];
        setSource(trendRes.value.data.source ?? "");
        raw.forEach((p) => {
          pastPoints.push({ time: p.time, timestamp: p.timestamp, past: p.aqi });
        });
      }

      // ── Future forecast ──────────────────────────────────────────
      const futurePoints: ChartPoint[] = [];
      if (forecastRes.status === "fulfilled") {
        const forecasts = forecastRes.value.data.forecasts ?? [];
        const lastPastTimestamp = pastPoints.length
          ? new Date(pastPoints[pastPoints.length - 1].timestamp!)
          : null;
        const hourly = interpolateHourlyForecast(forecasts, lastPastTimestamp, hours);
        futurePoints.push(...hourly);
      }

      // ── Combine: past → "Now" marker → future ──────────────────
      if (pastPoints.length > 0) {
        const lastPast = pastPoints[pastPoints.length - 1];
        setNowLabel(lastPast.time);
        // Bridge: carry last past value into first forecast point
        if (futurePoints.length > 0) {
          futurePoints[0] = { ...futurePoints[0], past: lastPast.past };
        }
      }

      setChartData([...pastPoints, ...futurePoints]);
      setLoading(false);
    });

    return () => { cancelled = true; };
  }, [cityKey, hours, forecastOnly]);

  if (loading) return <p className="placeholder">Loading AQI trend…</p>;
  if (chartData.length === 0) return <p className="placeholder">No trend data available.</p>;

  const tickInterval = Math.ceil(chartData.length / 8);
  const avgPast = chartData.filter(d => d.past).reduce((s, d) => s + (d.past ?? 0), 0)
    / (chartData.filter(d => d.past).length || 1);

  return (
    <div>
      {/* Legend labels */}
      <div style={{ display: "flex", gap: 20, marginBottom: 8, fontSize: 12, color: "var(--muted)" }}>
        {!forecastOnly && (
          <span style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <span style={{ display: "inline-block", width: 24, height: 2, background: aqiColor(avgPast), borderRadius: 2 }} />
            Past AQI (recorded)
          </span>
        )}
        <span style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <span style={{ display: "inline-block", width: 24, borderTop: "2px dashed #059669" }} />
          Forecast (predicted)
        </span>
        {nowLabel && (
          <span style={{ marginLeft: "auto", color: "#059669", fontWeight: 600 }}>
            📍 Now: {nowLabel}
          </span>
        )}
      </div>

      <ResponsiveContainer width="100%" height={280}>
        <ComposedChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />

          {/* AQI category bands */}
          <ReferenceLine y={50}  stroke="#22c55e" strokeDasharray="4 3" strokeOpacity={0.5} />
          <ReferenceLine y={100} stroke="#eab308" strokeDasharray="4 3" strokeOpacity={0.5} />
          <ReferenceLine y={150} stroke="#f97316" strokeDasharray="4 3" strokeOpacity={0.5} />
          <ReferenceLine y={200} stroke="#ef4444" strokeDasharray="4 3" strokeOpacity={0.5} />
          <ReferenceLine y={300} stroke="#a855f7" strokeDasharray="4 3" strokeOpacity={0.5} />

          {/* "Now" vertical line — only works if past/forecast share axis */}
          {nowLabel && chartData.some(d => d.isForecast) && (
            <RefLine
              x={nowLabel}
              stroke="#059669"
              strokeWidth={1.5}
              strokeDasharray="3 3"
              label={{ value: "Now ▶", position: "insideTopRight", fontSize: 10, fill: "#059669" }}
            />
          )}

          <XAxis
            dataKey="time"
            tick={{ fontSize: 11, fill: "var(--muted)" }}
            interval={tickInterval}
            tickLine={false}
            axisLine={{ stroke: "var(--border)" }}
          />
          <YAxis
            tick={{ fontSize: 11, fill: "var(--muted)" }}
            tickLine={false}
            axisLine={false}
            domain={[0, "auto"]}
            width={36}
          />
          <Tooltip content={<CustomTooltip />} />

          {/* Past — solid coloured line */}
          <Line
            type="monotone"
            dataKey="past"
            name="Past AQI"
            stroke={aqiColor(avgPast)}
            strokeWidth={2.5}
            dot={hours <= 24 ? { r: 2, fill: aqiColor(avgPast), strokeWidth: 1 } : false}
            activeDot={{ r: 4 }}
            connectNulls={false}
          />

          {/* Future — dashed green line */}
          <Line
            type="monotone"
            dataKey="forecast"
            name="Forecast AQI"
            stroke="#059669"
            strokeWidth={2.5}
            strokeDasharray="6 4"
            dot={{ r: 5, fill: "#059669", strokeWidth: 2, stroke: "#fff" }}
            activeDot={{ r: 6 }}
            connectNulls={false}
          />
        </ComposedChart>
      </ResponsiveContainer>

      {/* AQI category legend */}
      <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginTop: 8, fontSize: "0.74rem", color: "var(--muted)" }}>
        {[
          { label: "Good",           color: "#22c55e" },
          { label: "Moderate",       color: "#eab308" },
          { label: "Sensitive",      color: "#f97316" },
          { label: "Unhealthy",      color: "#ef4444" },
          { label: "Very Unhealthy", color: "#a855f7" },
          { label: "Hazardous",      color: "#7f1d1d" },
        ].map((e) => (
          <span key={e.label} style={{ display: "flex", alignItems: "center", gap: 4 }}>
            <span style={{ width: 10, height: 10, borderRadius: "50%", background: e.color, display: "inline-block" }} />
            {e.label}
          </span>
        ))}
        <span style={{ marginLeft: "auto" }}>
          {source === "live" ? "🟢 Live data" : "🟡 Historical data"}
        </span>
      </div>
    </div>
  );
}

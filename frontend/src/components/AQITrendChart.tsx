/**
 * AQI Trend Chart — Milestone 3
 * Renders hourly AQI history using Recharts LineChart.
 * Colour bands match the AQI category scale.
 */

import { useEffect, useState } from "react";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ReferenceLine, ResponsiveContainer, Legend,
} from "recharts";
import { getCityTrend } from "../services/api";

interface TrendPoint {
  time: string;
  timestamp: string;
  aqi: number;
}

interface AQITrendChartProps {
  cityKey: string;
  hours?: number;
}

function aqiColor(aqi: number): string {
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

// Custom dot coloured by AQI value
// eslint-disable-next-line @typescript-eslint/no-explicit-any
function ColoredDot(props: any) {
  const { cx, cy, payload } = props;
  if (!cx || !cy) return null;
  return (
    <circle
      cx={cx} cy={cy} r={3}
      fill={aqiColor(payload.aqi)}
      stroke="#fff" strokeWidth={1}
    />
  );
}

// Custom tooltip
// eslint-disable-next-line @typescript-eslint/no-explicit-any
function CustomTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null;
  const aqi = payload[0]?.value;
  return (
    <div style={{
      background: "#fff", border: "1px solid #bfdbfe",
      borderRadius: 8, padding: "8px 12px", fontSize: 13,
    }}>
      <p style={{ margin: 0, color: "var(--muted)", fontSize: 12 }}>{label}</p>
      <p style={{ margin: "4px 0 0", fontWeight: 700, color: aqiColor(aqi), fontSize: 16 }}>
        AQI {aqi}
      </p>
      <p style={{ margin: "2px 0 0", color: "var(--text)", fontSize: 12 }}>
        {aqiCategory(aqi)}
      </p>
    </div>
  );
}

export default function AQITrendChart({ cityKey, hours = 24 }: AQITrendChartProps) {
  const [data, setData] = useState<TrendPoint[]>([]);
  const [source, setSource] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);

    getCityTrend(cityKey, hours)
      .then((res) => {
        if (!cancelled) {
          setData(res.data.data ?? []);
          setSource(res.data.source ?? "");
        }
      })
      .catch(() => {
        if (!cancelled) setError("Trend data unavailable");
      })
      .finally(() => { if (!cancelled) setLoading(false); });

    return () => { cancelled = true; };
  }, [cityKey, hours]);

  if (loading) return <p className="placeholder">Loading AQI trend…</p>;
  if (error)   return <p className="placeholder">{error}</p>;
  if (data.length === 0) return <p className="placeholder">No trend data available.</p>;

  // Determine line colour by average AQI
  const avgAqi = data.reduce((s, d) => s + d.aqi, 0) / data.length;
  const lineColor = aqiColor(avgAqi);

  // Thin out x-axis ticks for readability
  const tickInterval = Math.ceil(data.length / 8);

  return (
    <div>
      <ResponsiveContainer width="100%" height={260}>
        <LineChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />

          {/* AQI category reference lines */}
          <ReferenceLine y={50}  stroke="#22c55e" strokeDasharray="4 4" strokeOpacity={0.6} />
          <ReferenceLine y={100} stroke="#eab308" strokeDasharray="4 4" strokeOpacity={0.6} />
          <ReferenceLine y={150} stroke="#f97316" strokeDasharray="4 4" strokeOpacity={0.6} />
          <ReferenceLine y={200} stroke="#ef4444" strokeDasharray="4 4" strokeOpacity={0.6} />
          <ReferenceLine y={300} stroke="#a855f7" strokeDasharray="4 4" strokeOpacity={0.6} />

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
          <Line
            type="monotone"
            dataKey="aqi"
            stroke={lineColor}
            strokeWidth={2}
            dot={<ColoredDot />}
            activeDot={{ r: 5, fill: lineColor }}
            name="AQI"
          />
        </LineChart>
      </ResponsiveContainer>

      {/* AQI category legend */}
      <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginTop: 8, fontSize: "0.74rem", color: "var(--muted)" }}>
        {[
          { label: "Good",        color: "#22c55e", y: 0   },
          { label: "Moderate",    color: "#eab308", y: 51  },
          { label: "Sensitive",   color: "#f97316", y: 101 },
          { label: "Unhealthy",   color: "#ef4444", y: 151 },
          { label: "Very Unhealthy", color: "#a855f7", y: 201 },
          { label: "Hazardous",   color: "#7f1d1d", y: 301 },
        ].map((e) => (
          <span key={e.label} style={{ display: "flex", alignItems: "center", gap: 4 }}>
            <span style={{ width: 10, height: 10, borderRadius: "50%", background: e.color, display: "inline-block" }} />
            {e.label}
          </span>
        ))}
        <span style={{ marginLeft: "auto" }}>
          {source === "live" ? "🟢 Live data" : "🟡 Historical"}
        </span>
      </div>
    </div>
  );
}


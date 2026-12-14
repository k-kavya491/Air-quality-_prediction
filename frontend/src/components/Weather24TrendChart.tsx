import { useEffect, useState } from "react";
import {
  ComposedChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
  ResponsiveContainer,
} from "recharts";
import { getWeatherTrend } from "../services/api";

interface WeatherPoint {
  time: string;
  pastTemperature?: number;
  pastHumidity?: number;
  futureTemperature?: number;
  futureHumidity?: number;
  isForecast?: boolean;
}

interface Props {
  cityKey: string;
  tempUnit: "celsius" | "fahrenheit";
}

function formatTemperature(value: number | undefined, unit: "celsius" | "fahrenheit") {
  if (value == null) return "—";
  return unit === "fahrenheit"
    ? `${Math.round(value * 9 / 5 + 32)} °F`
    : `${Math.round(value)} °C`;
}

export default function Weather24TrendChart({ cityKey, tempUnit }: Props) {
  const [data, setData] = useState<WeatherPoint[]>([]);
  const [pastSource, setPastSource] = useState("");
  const [futureSource, setFutureSource] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    getWeatherTrend(cityKey)
      .then((response) => {
        if (cancelled) return;
        const result = response.data;
        setPastSource(result.past_source);
        setFutureSource(result.future_source);

        const past: WeatherPoint[] = result.past.map((point) => ({
          time: point.time,
          pastTemperature: point.temperature_c == null
            ? undefined
            : tempUnit === "fahrenheit"
              ? point.temperature_c * 9 / 5 + 32
              : point.temperature_c,
          pastHumidity: point.humidity_percent == null ? undefined : point.humidity_percent,
        }));

        const future: WeatherPoint[] = result.future.map((point) => {
          const date = new Date(point.timestamp);
          return {
            time: date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
            futureTemperature: point.temperature_c == null
              ? undefined
              : tempUnit === "fahrenheit"
                ? point.temperature_c * 9 / 5 + 32
                : point.temperature_c,
            futureHumidity: point.humidity_percent == null ? undefined : point.humidity_percent,
            isForecast: true,
          };
        });

        if (past.length > 0 && future.length > 0) {
          future[0] = {
            ...future[0],
            pastTemperature: past[past.length - 1].pastTemperature,
            pastHumidity: past[past.length - 1].pastHumidity,
          };
        }

        setData([...past, ...future]);
      })
      .catch(() => {
        if (!cancelled) setData([]);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [cityKey, tempUnit]);

  if (loading) return <p className="placeholder">Loading 24-hour weather…</p>;
  if (data.length === 0) return <p className="placeholder">Weather data unavailable.</p>;

  return (
    <div>
      <ResponsiveContainer width="100%" height={280}>
        <ComposedChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
          {data.some((point) => point.isForecast) && (
            <ReferenceLine
              x={data.find((point) => point.isForecast)?.time}
              stroke="#059669"
              strokeDasharray="4 3"
            />
          )}
          <XAxis
            dataKey="time"
            tick={{ fontSize: 11, fill: "var(--muted)" }}
            interval="preserveStartEnd"
            tickLine={false}
          />
          <YAxis
            yAxisId="temperature"
            tick={{ fontSize: 11, fill: "var(--muted)" }}
            width={44}
            tickLine={false}
            axisLine={false}
          />
          <YAxis
            yAxisId="humidity"
            orientation="right"
            domain={[0, 100]}
            tick={{ fontSize: 11, fill: "var(--muted)" }}
            width={38}
            tickLine={false}
            axisLine={false}
          />
          <Tooltip
            formatter={(value, name) => [
              name === "Temperature"
                ? formatTemperature(Number(value), tempUnit)
                : `${Math.round(Number(value))}%`,
              name,
            ]}
          />
          <Line
            yAxisId="temperature"
            type="monotone"
            dataKey="pastTemperature"
            name="Temperature"
            stroke="#ef4444"
            strokeWidth={2.5}
            dot={false}
          />
          <Line
            yAxisId="temperature"
            type="monotone"
            dataKey="futureTemperature"
            name="Temperature Forecast"
            stroke="#ef4444"
            strokeWidth={2.5}
            strokeDasharray="6 4"
            dot={{ r: 4, fill: "#ef4444" }}
          />
          <Line
            yAxisId="humidity"
            type="monotone"
            dataKey="pastHumidity"
            name="Humidity"
            stroke="#2563eb"
            strokeWidth={2}
            dot={false}
          />
          <Line
            yAxisId="humidity"
            type="monotone"
            dataKey="futureHumidity"
            name="Humidity Forecast"
            stroke="#2563eb"
            strokeWidth={2}
            strokeDasharray="6 4"
            dot={{ r: 3, fill: "#2563eb" }}
          />
        </ComposedChart>
      </ResponsiveContainer>
      <p className="status-line" style={{ marginTop: 8 }}>
        Past: {pastSource === "live" ? "Live InfluxDB data" : "Historical dataset rebased to the present"}
        {" · "}Future: {futureSource === "live" ? "OpenWeatherMap 24-hour forecast" : "Forecast unavailable"}
      </p>
    </div>
  );
}

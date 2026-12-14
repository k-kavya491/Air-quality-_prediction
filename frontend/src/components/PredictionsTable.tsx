import { useEffect, useState } from "react";
import { getCityForecast } from "../services/api";
import type { ForecastResponse, ForecastHorizon } from "../services/api";

function aqiColor(aqi: number | null | undefined): string {
  if (aqi == null) return "var(--muted)";
  if (aqi <= 50)  return "#22c55e";
  if (aqi <= 100) return "#eab308";
  if (aqi <= 150) return "#f97316";
  if (aqi <= 200) return "#ef4444";
  if (aqi <= 300) return "#a855f7";
  return "#7f1d1d";
}

interface PredictionsTableProps {
  city?: string;
}

function outdoorIcon(activity: string): string {
  if (activity === "unrestricted") return "✅";
  if (activity === "moderate")     return "🟡";
  if (activity === "limit")        return "🟠";
  return "🔴";
}

function outdoorLabel(activity: string): string {
  if (activity === "unrestricted") return "Safe for outdoor activity";
  if (activity === "moderate")     return "Moderate outdoor activity OK";
  if (activity === "limit")        return "Limit outdoor activity";
  return "Avoid outdoor activity";
}

function forecastTime(forecast: ForecastHorizon): string {
  if (!forecast.forecast_timestamp) {
    return forecast.horizon_hours === 1
      ? "In 1 hour"
      : `In ${forecast.horizon_hours} hours`;
  }
  return new Date(forecast.forecast_timestamp).toLocaleString([], {
    weekday: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function PredictionsTable({ city = "visakhapatnam" }: PredictionsTableProps) {
  const [data, setData] = useState<ForecastResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    setData(null);

    getCityForecast(city)
      .then((res) => { if (!cancelled) setData(res.data); })
      .catch((err: unknown) => {
        if (!cancelled) {
          const msg = err instanceof Error ? err.message : "Unable to load forecast";
          setError(msg);
        }
      })
      .finally(() => { if (!cancelled) setLoading(false); });

    return () => { cancelled = true; };
  }, [city]);

  if (loading) return <p className="status-line">Loading forecast for {city}…</p>;
  if (error)   return <p className="status-line">Forecast unavailable right now.</p>;
  if (!data)   return <p className="status-line">No forecast available.</p>;

  const observationDate = new Date(data.last_observation).toLocaleString();

  return (
    <div>
      <p className="subtitle">
        Predicted air quality for the next 24 hours · Last reading: <strong>{observationDate}</strong>
      </p>

      {data.using_older_window && (
        <div style={{
          padding: "10px 14px", marginBottom: 12,
          border: "1px solid #f59e0b", borderRadius: 8,
          backgroundColor: "rgba(245,158,11,0.08)",
        }}>
          <strong>⚠️ Using earlier data</strong>
          <p style={{ margin: "6px 0 0", fontSize: "0.86rem", color: "var(--muted)" }}>
            The most recent readings did not meet quality standards. This forecast is based on an earlier valid period.
          </p>
        </div>
      )}

      {/* Forecast cards — one per horizon */}
      <div className="forecast-cards-grid" style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px,1fr))", gap: 12, marginBottom: 20 }}>
        {data.forecasts.map((f: ForecastHorizon) => {
          const ha = f.health_advice;
          const pi = f.prediction_interval;
          const aqi = f.gru ?? f.lstm ?? f.persistence;
          const color = ha?.color ?? aqiColor(aqi);
          return (
            <div key={f.horizon_hours} style={{
              background: "var(--card)",
              border: "1px solid var(--border)",
              borderTop: `4px solid ${color}`,
              borderRadius: 10,
              padding: 16,
            }}>
              <p style={{ margin: "0 0 6px", fontSize: "0.78rem", color: "var(--muted)", fontWeight: 600 }}>
                {forecastTime(f)}
              </p>
              <p style={{ margin: 0, fontSize: 32, fontWeight: 700, color }}>
                {aqi != null ? Math.round(aqi) : "—"}
              </p>
              {ha && (
                <>
                  <p style={{ margin: "4px 0 0", fontSize: "0.82rem", color, fontWeight: 600 }}>
                    {ha.category}
                  </p>
                  <p style={{ margin: "6px 0 0", fontSize: "0.76rem", color: "var(--muted)" }}>
                    {outdoorIcon(ha.outdoor_activity)} {outdoorLabel(ha.outdoor_activity)}
                  </p>
                </>
              )}
              {pi && (
                <p style={{ margin: "4px 0 0", fontSize: "0.74rem", color: "var(--muted)" }}>
                  Range: {Math.round(pi.lower_90)} – {Math.round(pi.upper_90)}
                </p>
              )}
            </div>
          );
        })}
      </div>

      {/* Health guidance panel — worst upcoming hour */}
      {(() => {
        const worst = [...data.forecasts].sort((a, b) => (b.gru ?? 0) - (a.gru ?? 0))[0];
        const ha = worst?.health_advice;
        if (!ha) return null;
        return (
          <div style={{
            padding: "14px 16px", borderRadius: 8, marginBottom: 16,
            backgroundColor: "var(--bg)",
            border: `1px solid var(--border)`,
          }}>
            <strong style={{ color: "var(--text)" }}>⚕️ Health Advice for the Next 24 Hours</strong>
            <p style={{ margin: "8px 0 4px", fontSize: "0.88rem" }}>{ha.health_message}</p>
            <p style={{ margin: "0 0 8px", fontSize: "0.84rem", color: "var(--muted)" }}>
              For children, elderly and those with breathing conditions: {ha.sensitive_message}
            </p>
            <ul style={{ margin: 0, paddingLeft: 20, fontSize: "0.84rem", color: "var(--muted)", lineHeight: 1.7 }}>
              {ha.recommended_actions.map((a: string, i: number) => <li key={i}>{a}</li>)}
            </ul>
          </div>
        );
      })()}

      {/* Summary table */}
      <table>
        <thead>
          <tr>
            <th>Time</th>
            <th>Predicted AQI</th>
            <th>Air Quality</th>
            <th>Likely Range</th>
          </tr>
        </thead>
        <tbody>
          {data.forecasts.map((f: ForecastHorizon) => {
            const ha = f.health_advice;
            const pi = f.prediction_interval;
            const aqi = f.gru ?? f.lstm ?? f.persistence;
            return (
              <tr key={f.horizon_hours}>
                <td><strong>
                  {forecastTime(f)}
                </strong></td>
                <td style={{ fontWeight: 700, color: ha?.color ?? aqiColor(f.gru ?? f.lstm ?? f.persistence) }}>
                  {f.gru != null ? Math.round(f.gru) : f.lstm != null ? Math.round(f.lstm) : f.persistence != null ? Math.round(f.persistence) : "—"}
                </td>
                <td>
                  {ha ? (
                    <span style={{ color: ha.color, fontWeight: 600, fontSize: "0.88rem" }}>
                      {ha.category}
                    </span>
                  ) : "—"}
                </td>
                <td style={{ fontSize: "0.84rem", color: "var(--muted)" }}>
                  {pi ? `${Math.round(pi.lower_90)} – ${Math.round(pi.upper_90)}` : "—"}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>

      <p className="status-line" style={{ marginTop: 10 }}>
        ⚠️ These are estimates only — do not make health decisions based on forecasts alone.
      </p>
    </div>
  );
}




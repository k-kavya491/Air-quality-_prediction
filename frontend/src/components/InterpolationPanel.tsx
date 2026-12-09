import { useEffect, useState } from "react";
import {
  compareInterpolationMethods,
  getCityHeatmap,
  getInterpolatedAQI,
} from "../services/api";
import type {
  ComparisonResponse,
  HeatmapPoint,
  HeatmapResponse,
  InterpolatedAQIResponse,
} from "../services/api";
import PollutionMap from "./PollutionMap";
import type { MapStation } from "./PollutionMap";
import SectionCard from "./SectionCard";
import StatCard from "./StatCard";

interface InterpolationPanelProps {
  latitude: number;
  longitude: number;
  cityKey: string;
}

type Method = "idw" | "kriging";

function aqiLabel(aqi: number | null | undefined): string {
  if (aqi == null) return "—";
  if (aqi <= 50)  return "Good";
  if (aqi <= 100) return "Moderate";
  if (aqi <= 150) return "Unhealthy for Sensitive Groups";
  if (aqi <= 200) return "Unhealthy";
  if (aqi <= 300) return "Very Unhealthy";
  return "Hazardous";
}

function aqiAccent(aqi: number | null | undefined): string {
  if (aqi == null) return "var(--muted)";
  if (aqi <= 50)  return "#22c55e";
  if (aqi <= 100) return "#eab308";
  if (aqi <= 150) return "#f97316";
  if (aqi <= 200) return "#ef4444";
  if (aqi <= 300) return "#a855f7";
  return "#7f1d1d";
}

const METHOD_LABELS: Record<Method, string> = {
  idw: "Distance-Weighted",
  kriging: "Statistical",
};

export default function InterpolationPanel({
  latitude,
  longitude,
  cityKey,
}: InterpolationPanelProps) {
  const [method, setMethod] = useState<Method>("idw");
  const [estimate, setEstimate] = useState<InterpolatedAQIResponse | null>(null);
  const [comparison, setComparison] = useState<ComparisonResponse | null>(null);
  const [heatmap, setHeatmap] = useState<HeatmapResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!latitude || !longitude) return;

    let cancelled = false;
    setLoading(true);
    setError(null);
    setEstimate(null);
    setComparison(null);
    setHeatmap(null);

    Promise.all([
      getInterpolatedAQI(latitude, longitude, method),
      compareInterpolationMethods(latitude, longitude),
      getCityHeatmap(cityKey, method),
    ])
      .then(([est, comp, hm]) => {
        if (!cancelled) {
          setEstimate(est.data);
          setComparison(comp.data);
          setHeatmap(hm.data);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Air quality data unavailable"
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => { cancelled = true; };
  }, [latitude, longitude, method, cityKey]);

  const mapStations: MapStation[] =
    (comparison?.stations ?? estimate?.stations ?? []).map((s) => ({
      id: s.station_id,
      name: s.station_name,
      latitude: s.latitude,
      longitude: s.longitude,
      distance_km: s.distance_km,
      source: s.source,
      aqi_value: s.value,
      measurements: [],
    }));

  const heatmapGrid: HeatmapPoint[] = heatmap?.grid ?? [];

  const cellSizeDeg =
    heatmap && heatmap.grid_rows > 1
      ? Math.abs(
          heatmap.grid[heatmap.grid_cols]
            ? heatmap.grid[heatmap.grid_cols].lat - heatmap.grid[0].lat
            : 0.05
        )
      : 0.05;

  return (
    <div>
      {/* Controls */}
      <div className="toolbar" style={{ marginBottom: 16 }}>
        <div>
          <p className="subtitle">
            Estimates air quality at any location using nearby monitoring stations.
          </p>
        </div>
        <div className="toolbar-controls">
          <select
            className="select"
            value={method}
            onChange={(e) => setMethod(e.target.value as Method)}
          >
            <option value="idw">Distance-Weighted Method</option>
            <option value="kriging">Statistical Method</option>
          </select>
        </div>
      </div>

      {loading && <p className="status-line">Loading air quality estimate…</p>}
      {error && <div className="error-box">⚠️ {error}</div>}

      {/* Estimate stats */}
      {estimate && (
        <div className="stats">
          <StatCard
            icon="📍"
            title="Estimated Air Quality"
            value={estimate.estimated_aqi != null ? estimate.estimated_aqi.toFixed(0) : "—"}
            sub={aqiLabel(estimate.estimated_aqi)}
            accent={aqiAccent(estimate.estimated_aqi)}
          />
          <StatCard
            icon="📡"
            title="Nearby Stations Used"
            value={estimate.stations_used}
            sub={estimate.is_covered ? "✅ Good coverage" : "⚠️ Limited coverage"}
            accent={estimate.is_covered ? "#059669" : "#059669"}
          />
          <StatCard
            icon="📏"
            title="Nearest Station"
            value={
              estimate.nearest_station_km != null
                ? `${estimate.nearest_station_km.toFixed(1)} km`
                : "—"
            }
            sub="Distance to closest monitor"
            accent="#059669"
          />
        </div>
      )}

      {estimate?.warning && (
        <p className="status-line">ℹ️ {estimate.warning}</p>
      )}

      {/* Map */}
      {(mapStations.length > 0 || heatmapGrid.length > 0) && (
        <SectionCard
          id="interpolation-map"
          title="Air Quality Map"
          icon="🗺️"
          accent="#059669"
        >
          <PollutionMap
            latitude={latitude}
            longitude={longitude}
            stations={mapStations}
            interpolatedPoint={
              estimate?.estimated_aqi != null
                ? {
                    lat: latitude,
                    lon: longitude,
                    aqi: estimate.estimated_aqi,
                    method: estimate.method,
                  }
                : null
            }
            heatmapGrid={heatmapGrid}
            cellSizeDeg={cellSizeDeg}
          />
        </SectionCard>
      )}

      {/* Method comparison */}
      {comparison && (
        <SectionCard
          id="method-comparison"
          title="Estimation Method Comparison"
          icon="⚖️"
          accent="#059669"
        >
          <table>
            <thead>
              <tr>
                <th>Method</th>
                <th>Estimated AQI</th>
                <th>Air Quality</th>
                <th>Stations Used</th>
                <th>Coverage</th>
              </tr>
            </thead>
            <tbody>
              {[comparison.idw, comparison.kriging].map((r) => (
                <tr key={r.method}>
                  <td><strong>{METHOD_LABELS[r.method as Method] ?? r.method}</strong></td>
                  <td>{r.estimated_value != null ? r.estimated_value.toFixed(0) : "—"}</td>
                  <td>{aqiLabel(r.estimated_value)}</td>
                  <td>{r.stations_used}</td>
                  <td>{r.is_covered ? "✅ Good" : "⚠️ Limited"}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {comparison.better_method && (
            <p className="status-line" style={{ marginTop: 10 }}>
              More accurate method for this location:{" "}
              <strong>{METHOD_LABELS[comparison.better_method as Method] ?? comparison.better_method}</strong>
            </p>
          )}
        </SectionCard>
      )}

      {heatmap && heatmap.warning && (
        <p className="status-line">ℹ️ {heatmap.warning}</p>
      )}
    </div>
  );
}



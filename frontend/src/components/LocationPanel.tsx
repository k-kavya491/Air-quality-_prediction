import { useEffect, useState } from "react";
import useGeolocation from "../hooks/useGeolocation";
import { getCurrentAirQuality } from "../services/api";
import { colorFor } from "../utils/aqi";
import PollutionMap, { type MapStation } from "./PollutionMap";

const SOURCE_LABELS: Record<string, string> = {
  waqi: "Reported by a WAQI station",
  openaq_calculated: "Calculated from PM readings",
};

interface AQIReading {
  value: number;
  category: string;
  station: string | null;
  source: string;
  timestamp?: string | null;
}

interface AirQualityData {
  aqi: AQIReading | null;
  stations: MapStation[];
  pollutants: { parameter: string; value: number; unit: string | null }[];
  warnings: string[];
}

export default function LocationPanel() {
  const { status, location, error, requestLocation } = useGeolocation();
  const [air, setAir] = useState<AirQualityData | null>(null);
  const [airError, setAirError] = useState<string | null>(null);

  const lat = location?.latitude;
  const lon = location?.longitude;

  useEffect(() => {
    if (lat == null || lon == null) return;
    let cancelled = false;
    setAir(null);
    setAirError(null);
    getCurrentAirQuality(lat, lon)
      .then((res) => { if (!cancelled) setAir(res.data as AirQualityData); })
      .catch((err: unknown) => {
        if (!cancelled) {
          const msg = typeof err === "object" && err !== null && "response" in err
            ? (err as { response?: { data?: { detail?: string } } }).response?.data?.detail
            : undefined;
          setAirError(msg || "Could not load air quality.");
        }
      });
    return () => { cancelled = true; };
  }, [lat, lon]);

  // ── Not yet shared location ──────────────────────────────────────────
  if (status === "idle") {
    return (
      <div>
        <p className="placeholder">
          Share your location to see air quality near you.
        </p>
        <button className="btn" onClick={requestLocation} style={{ marginTop: 10 }}>
          📍 Share my location
        </button>
      </div>
    );
  }

  if (status === "requesting") {
    return <p className="placeholder">Finding your location…</p>;
  }

  // ── Location found ───────────────────────────────────────────────────
  return (
    <div>
      {error && <div className="error-box">{error.message}</div>}

      {location && (
        /* Side-by-side: info left, map right */
        <div className="location-mobile-grid" style={{ display: "grid", gridTemplateColumns: "220px 1fr", gap: 20, alignItems: "start" }}>

          {/* Left — coords + AQI */}
          <div>
            <div style={{ marginBottom: 12, fontSize: 13, lineHeight: 1.8 }}>
              <div><span style={{ color: "var(--muted)" }}>Latitude</span> <strong>{location.latitude.toFixed(5)}</strong></div>
              <div><span style={{ color: "var(--muted)" }}>Longitude</span> <strong>{location.longitude.toFixed(5)}</strong></div>
              {location.accuracy_m != null && (
                <div><span style={{ color: "var(--muted)" }}>Accuracy</span> ± {Math.round(location.accuracy_m)} m</div>
              )}
              <div style={{ color: "var(--muted)", fontSize: 11, marginTop: 4 }}>
                {new Date(location.captured_at).toLocaleString()}
              </div>
            </div>

            {/* AQI near user */}
            {!air && !airError && (
              <p className="placeholder" style={{ fontSize: 12 }}>Loading air quality…</p>
            )}
            {airError && <p className="status-line">{airError}</p>}
            {air?.aqi && (
              <div style={{
                background: "var(--bg)", borderRadius: 10,
                padding: "14px 16px", border: "1px solid var(--border)",
              }}>
                <p style={{ margin: "0 0 4px", fontSize: 11, color: "var(--muted)", fontWeight: 600, textTransform: "uppercase" }}>
                  Air Quality Near You
                </p>
                <p style={{ margin: 0, fontSize: 36, fontWeight: 700, color: colorFor(air.aqi.category), lineHeight: 1 }}>
                  {air.aqi.value}
                </p>
                <p style={{ margin: "4px 0 6px", fontWeight: 600, color: colorFor(air.aqi.category), fontSize: 13 }}>
                  {air.aqi.category}
                </p>
                <p style={{ margin: 0, fontSize: 11, color: "var(--muted)" }}>
                  {SOURCE_LABELS[air.aqi.source] || air.aqi.source}
                </p>
                {air.aqi.station && (
                  <p style={{ margin: "4px 0 0", fontSize: 11, color: "var(--muted)" }}>
                    📍 {air.aqi.station}
                  </p>
                )}
              </div>
            )}
            {air && !air.aqi && (
              <p className="placeholder" style={{ fontSize: 12 }}>No AQI reading nearby.</p>
            )}

            {/* Refresh button */}
            <button
              className="btn btn-ghost btn-sm"
              onClick={requestLocation}
              style={{ marginTop: 12, width: "100%" }}
            >
              🔄 Refresh location
            </button>
          </div>

          {/* Right — map */}
          <div style={{ borderRadius: 10, overflow: "hidden", border: "1px solid var(--border)", minHeight: 260 }}>
            <PollutionMap
              latitude={location.latitude}
              longitude={location.longitude}
              stations={air?.stations ?? []}
            />
          </div>
        </div>
      )}
    </div>
  );
}

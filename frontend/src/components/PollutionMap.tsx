import { CircleMarker, MapContainer, Popup, TileLayer, Rectangle } from "react-leaflet";

export interface MapStation {
  id: string;
  name: string;
  latitude: number;
  longitude: number;
  distance_km?: number | null;
  source: string;
  last_updated?: string | null;
  aqi_value?: number | null;
  measurements: {
    parameter: string;
    value: number;
    unit?: string | null;
    timestamp: string;
    source: string;
  }[];
}

export interface HeatmapPoint {
  lat: number;
  lon: number;
  aqi: number | null;
  is_covered: boolean;
}

interface PollutionMapProps {
  latitude: number;
  longitude: number;
  stations: MapStation[];
  interpolatedPoint?: {
    lat: number;
    lon: number;
    aqi: number;
    method: string;
  } | null;
  heatmapGrid?: HeatmapPoint[];
  cellSizeDeg?: number; // approximate grid cell size in degrees
}

/** AQI colour matching the backend aqi_category scale */
function aqiColor(aqi: number | null | undefined): string {
  if (aqi == null) return "var(--muted)";
  if (aqi <= 50)  return "#22c55e";   // Good
  if (aqi <= 100) return "#eab308";   // Moderate
  if (aqi <= 150) return "#f97316";   // Unhealthy for Sensitive
  if (aqi <= 200) return "#ef4444";   // Unhealthy
  if (aqi <= 300) return "#a855f7";   // Very Unhealthy
  return "#7f1d1d";                   // Hazardous
}

function aqiLabel(aqi: number | null | undefined): string {
  if (aqi == null) return "No data";
  if (aqi <= 50)  return "Good";
  if (aqi <= 100) return "Moderate";
  if (aqi <= 150) return "Unhealthy for Sensitive Groups";
  if (aqi <= 200) return "Unhealthy";
  if (aqi <= 300) return "Very Unhealthy";
  return "Hazardous";
}

export default function PollutionMap({
  latitude,
  longitude,
  stations,
  interpolatedPoint,
  heatmapGrid,
  cellSizeDeg = 0.05,
}: PollutionMapProps) {
  return (
    <div>
      <div
        style={{
          height: 420,
          width: "100%",
          borderRadius: 12,
          overflow: "hidden",
        }}
      >
        <MapContainer
          center={[latitude, longitude]}
          zoom={11}
          scrollWheelZoom={false}
          style={{ height: "100%", width: "100%" }}
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />

          {/* Heatmap grid rectangles */}
          {heatmapGrid &&
            heatmapGrid.map((point, idx) => {
              const half = cellSizeDeg / 2;
              return (
                <Rectangle
                  key={`hm-${idx}`}
                  bounds={[
                    [point.lat - half, point.lon - half],
                    [point.lat + half, point.lon + half],
                  ]}
                  pathOptions={{
                    color: "transparent",
                    fillColor: aqiColor(point.aqi),
                    fillOpacity: point.is_covered ? 0.35 : 0.12,
                    weight: 0,
                  }}
                >
                  <Popup>
                    <strong>Air quality here</strong>
                    <p>Reading: {point.aqi != null ? point.aqi.toFixed(0) : "—"}</p>
                    <p>{aqiLabel(point.aqi)}</p>
                    <p>{point.is_covered ? "✅ Good monitoring coverage" : "⚠️ Limited monitors nearby"}</p>
                  </Popup>
                </Rectangle>
              );
            })}

          {/* Query / selected location */}
          <CircleMarker
            center={[latitude, longitude]}
            radius={9}
            pathOptions={{
              color: "#059669",
              fillColor: "#059669",
              fillOpacity: 0.9,
            }}
          >
            <Popup>
              <strong>Selected location</strong>
              <p>
                {latitude.toFixed(5)}, {longitude.toFixed(5)}
              </p>
            </Popup>
          </CircleMarker>

          {/* Interpolated estimate marker */}
          {interpolatedPoint && (
            <CircleMarker
              center={[interpolatedPoint.lat, interpolatedPoint.lon]}
              radius={12}
              pathOptions={{
                color: "var(--text)",
                fillColor: aqiColor(interpolatedPoint.aqi),
                fillOpacity: 0.95,
                weight: 2,
              }}
            >
              <Popup>
                <strong>Interpolated AQI</strong>
                <p>
                  Method: <strong>{interpolatedPoint.method.toUpperCase()}</strong>
                </p>
                <p>
                  AQI: <strong>{interpolatedPoint.aqi.toFixed(1)}</strong>
                </p>
                <p>Category: {aqiLabel(interpolatedPoint.aqi)}</p>
              </Popup>
            </CircleMarker>
          )}

          {/* Monitoring station markers — colour-coded by AQI */}
          {stations
            .filter(
              (s) =>
                Number.isFinite(s.latitude) &&
                Number.isFinite(s.longitude)
            )
            .map((station) => (
              <CircleMarker
                key={station.id}
                center={[station.latitude, station.longitude]}
                radius={8}
                pathOptions={{
                  color: "var(--text)",
                  fillColor: aqiColor(station.aqi_value),
                  fillOpacity: 0.9,
                  weight: 1.5,
                }}
              >
                <Popup>
                  <strong>{station.name}</strong>
                  <p>Source: {station.source}</p>
                  {station.aqi_value != null && (
                    <p>
                      Air Quality: <strong>{station.aqi_value}</strong>
                      {" — "}{aqiLabel(station.aqi_value)}
                    </p>
                  )}
                  {station.distance_km != null && (
                    <p>Distance: {station.distance_km.toFixed(1)} km away</p>
                  )}
                  {station.last_updated && (
                    <p>
                      Updated:{" "}
                      {new Date(station.last_updated).toLocaleString()}
                    </p>
                  )}
                  {station.measurements.length > 0 && (
                    <ul>
                      {station.measurements.map((m, i) => (
                        <li key={`${m.parameter}-${i}`}>
                          {m.parameter.toUpperCase()}: {m.value}{" "}
                          {m.unit ?? ""}
                        </li>
                      ))}
                    </ul>
                  )}
                </Popup>
              </CircleMarker>
            ))}
        </MapContainer>
      </div>

      {/* Legend */}
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          gap: "8px",
          marginTop: "10px",
          fontSize: "0.78rem",
        }}
      >
        {[
          { label: "Good (0–50)", color: "#22c55e" },
          { label: "Moderate (51–100)", color: "#eab308" },
          { label: "Sensitive (101–150)", color: "#f97316" },
          { label: "Unhealthy (151–200)", color: "#ef4444" },
          { label: "Very Unhealthy (201–300)", color: "#a855f7" },
          { label: "Hazardous (301+)", color: "#7f1d1d" },
        ].map((entry) => (
          <span key={entry.label} style={{ display: "flex", alignItems: "center", gap: 4 }}>
            <span
              style={{
                width: 12,
                height: 12,
                borderRadius: "50%",
                backgroundColor: entry.color,
                display: "inline-block",
              }}
            />
            {entry.label}
          </span>
        ))}
      </div>

      <p className="placeholder" style={{ marginTop: 6 }}>
        🔵 Selected location &nbsp;·&nbsp;
        ⬤ Monitoring stations (colour = air quality)
        {heatmapGrid && heatmapGrid.length > 0 && (
          <> &nbsp;·&nbsp; Shaded area = estimated air quality across the city</>
        )}
      </p>
    </div>
  );
}



import { Link, useLocation } from "react-router-dom";

export default function Sidebar() {
  const location = useLocation();
  const isM3 = location.pathname === "/milestone3";
  const isDash = location.pathname === "/";

  return (
    <nav className="sidebar">
      <Link
        to="/"
        className="nav-link"
        style={{ fontWeight: 700, borderLeftColor: isDash ? "var(--accent)" : "transparent" }}
      >
        🌿 Dashboard
      </Link>

      <Link
        to="/milestone3"
        className="nav-link"
        style={{
          fontWeight: 700,
          background: isM3 ? "var(--accent-light)" : "transparent",
          borderLeftColor: isM3 ? "var(--accent)" : "transparent",
          color: isM3 ? "var(--accent)" : undefined,
        }}
      >
        ✨ Smart AQ (M3)
      </Link>

      <div style={{ height: 1, background: "var(--border)", margin: "6px 4px" }} />

      {/* Dashboard section links */}
      {isDash && (
        <>
          <a href="#stations"      className="nav-link">📊 Air Quality</a>
          <a href="#categories"    className="nav-link">🎨 Categories</a>
          <a href="#weather"       className="nav-link">🌤️ Weather</a>
          <a href="#pollutants"    className="nav-link">🧪 Pollution Levels</a>
          <a href="#traffic"       className="nav-link">🚦 Traffic</a>
          <a href="#location"      className="nav-link">📍 My Location</a>
          <a href="#interpolation" className="nav-link">🗺️ Air Quality Map</a>
          <a href="#route"         className="nav-link">🛣️ Route Planner</a>
          <a href="#predictions"   className="nav-link">🔮 Forecast</a>
        </>
      )}

      {/* Milestone 3 section links */}
      {isM3 && (
        <>
          <a href="#trend"         className="nav-link">📈 AQI Trend</a>
          <a href="#m3-map"        className="nav-link">🗺️ AQI Map</a>
          <a href="#m3-alerts"     className="nav-link">🚨 Live Alerts</a>
          <a href="#m3-routes"     className="nav-link">🛣️ Route Planner</a>
          <a href="#m3-forecast"   className="nav-link">🔮 Forecast</a>
        </>
      )}

      <div style={{ height: 1, background: "var(--border)", margin: "6px 4px" }} />

      <Link to="/profile" className="nav-link">👤 My Profile</Link>
    </nav>
  );
}

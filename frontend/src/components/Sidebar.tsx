import { Link, useLocation } from "react-router-dom";
import { useAppContext } from "../services/appContext";

function scrollTo(id: string) {
  const el = document.getElementById(id);
  if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
}

export default function Sidebar() {
  const location = useLocation();
  const { darkMode, toggleDarkMode, activeTab } = useAppContext();

  const isM3       = location.pathname === "/alerts-forecast";
  const isDash     = location.pathname === "/";
  const isProfile  = location.pathname === "/profile";
  const isSettings = location.pathname === "/settings";

  const now = new Date();
  const timeStr = now.toLocaleString("en-IN", {
    month: "short", day: "numeric", year: "numeric",
    hour: "2-digit", minute: "2-digit",
  });

  const dashLinks = [
    { id: "stations",   icon: "📊", label: "Air Quality" },
    { id: "weather",    icon: "🌤️", label: "Weather & Traffic" },
    { id: "pollutants", icon: "🧪", label: "Pollution Levels" },
    { id: "location",   icon: "📍", label: "My Location" },
  ];

  // Show different links based on active tab in Alerts & Forecast
  const m3TabLinks: Record<string, { id: string; icon: string; label: string }[]> = {
    overview: [
      { id: "trend",   icon: "📈", label: "AQI History & Forecast" },
      { id: "m3-map",  icon: "🗺️", label: "Air Quality Map" },
    ],
    alerts: [
      { id: "m3-advisory", icon: "🩺", label: "Health Advisory" },
      { id: "m3-alerts",   icon: "🚨", label: "Live Alerts" },
    ],
    routes: [
      { id: "m3-routes", icon: "🛣️", label: "Route Planner" },
    ],
    forecast: [
      { id: "m3-forecast",       icon: "🔮", label: "1–24h Forecast" },
      { id: "m3-forecast-trend", icon: "📈", label: "AQI History & Forecast" },
    ],
  };

  const activeLinks = isDash
    ? dashLinks
    : isM3
    ? (m3TabLinks[activeTab] ?? m3TabLinks["overview"])
    : [];

  const navLinkClass = (active: boolean) => `nav-link${active ? " active" : ""}`;

  return (
    <aside className="sidebar">
      {/* Brand */}
      <div className="sidebar-brand">
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <span style={{ fontSize: 28 }}>🌿</span>
          <div>
            <div className="sidebar-brand-title">AirSense</div>
            <div className="sidebar-brand-sub">Breathe Better. Live Healthier.</div>
          </div>
        </div>
      </div>

      {/* Nav links */}
      <nav className="sidebar-nav">
        <Link to="/" className={navLinkClass(isDash)}>
          <span className="nav-link-icon">🏠</span> Dashboard
        </Link>

        <Link to="/alerts-forecast" className={navLinkClass(isM3)}>
          <span className="nav-link-icon">🚨</span> Alerts & Forecast
        </Link>

        <div className="sidebar-divider" />

        {activeLinks.map((item) => (
          <button
            key={item.id}
            className="nav-link"
            onClick={() => scrollTo(item.id)}
          >
            <span className="nav-link-icon">{item.icon}</span>
            {item.label}
          </button>
        ))}

        {activeLinks.length > 0 && <div className="sidebar-divider" />}

        <Link to="/profile" className={navLinkClass(isProfile)}>
          <span className="nav-link-icon">👤</span> My Profile
        </Link>

        <Link to="/settings" className={navLinkClass(isSettings)}>
          <span className="nav-link-icon">⚙️</span> Settings
        </Link>

        {/* Dark mode quick toggle */}
        <button
          className="nav-link"
          onClick={toggleDarkMode}
          style={{ marginTop: 4 }}
        >
          <span className="nav-link-icon">{darkMode ? "☀️" : "🌙"}</span>
          {darkMode ? "Light Mode" : "Dark Mode"}
        </button>
      </nav>

      {/* Footer */}
      <div className="sidebar-footer">
        <div className="sidebar-status">
          <div className="sidebar-status-dot" />
          <div>
            <div style={{ color: "#fff", fontWeight: 600, fontSize: 12 }}>Live Data</div>
            <div style={{ fontSize: 10, marginTop: 2 }}>Last Updated</div>
            <div style={{ fontSize: 10 }}>{timeStr}</div>
          </div>
          <span style={{ marginLeft: "auto", fontSize: 20 }}>🌿</span>
        </div>
      </div>
    </aside>
  );
}

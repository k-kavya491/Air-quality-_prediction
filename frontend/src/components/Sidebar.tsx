import { Link, useLocation } from "react-router-dom";

interface NavItem {
  sectionId: string;
  icon: string;
  label: string;
}

function scrollTo(id: string) {
  const el = document.getElementById(id);
  if (el) {
    el.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

export default function Sidebar() {
  const location = useLocation();
  const isM3 = location.pathname === "/alerts-forecast";
  const isDash = location.pathname === "/";

  const now = new Date();
  const timeStr = now.toLocaleString("en-IN", {
    month: "short", day: "numeric", year: "numeric",
    hour: "2-digit", minute: "2-digit",
  });

  const dashLinks: NavItem[] = [
    { sectionId: "stations",      icon: "📊", label: "Air Quality" },
    { sectionId: "categories",    icon: "🎨", label: "Categories" },
    { sectionId: "weather",       icon: "🌤️", label: "Weather" },
    { sectionId: "pollutants",    icon: "🧪", label: "Pollution Levels" },
    { sectionId: "traffic",       icon: "🚦", label: "Traffic" },
    { sectionId: "location",      icon: "📍", label: "My Location" },
  ];

  const m3Links: NavItem[] = [
    { sectionId: "trend",       icon: "📈", label: "AQI Trend" },
    { sectionId: "m3-alerts",   icon: "🚨", label: "Live Alerts" },
    { sectionId: "m3-routes",   icon: "🛣️", label: "Route Planner" },
    { sectionId: "m3-forecast", icon: "🔮", label: "Forecast" },
  ];

  const activeLinks = isDash ? dashLinks : isM3 ? m3Links : [];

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
        {/* Dashboard */}
        <Link to="/" className={`nav-link${isDash ? " active" : ""}`}>
          <span className="nav-link-icon">🏠</span>
          Dashboard
        </Link>

        {/* Alerts & Forecast */}
        <Link to="/alerts-forecast" className={`nav-link${isM3 ? " active" : ""}`}>
          <span className="nav-link-icon">🚨</span>
          Alerts & Forecast
        </Link>

        <div className="sidebar-divider" />

        {/* Section scroll links — use onClick, never change URL */}
        {activeLinks.map((item) => (
          <button
            key={item.sectionId}
            className="nav-link"
            onClick={() => scrollTo(item.sectionId)}
          >
            <span className="nav-link-icon">{item.icon}</span>
            {item.label}
          </button>
        ))}

        <div className="sidebar-divider" />

        <Link to="/profile" className="nav-link">
          <span className="nav-link-icon">👤</span>
          My Profile
        </Link>
      </nav>

      {/* Footer status */}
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

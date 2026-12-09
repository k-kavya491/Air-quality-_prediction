import { Link, useLocation } from "react-router-dom";

interface NavItem {
  to?: string;
  href?: string;
  icon: string;
  label: string;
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
    { href: "#stations",      icon: "📊", label: "Air Quality" },
    { href: "#categories",    icon: "🎨", label: "Categories" },
    { href: "#weather",       icon: "🌤️", label: "Weather" },
    { href: "#pollutants",    icon: "🧪", label: "Pollution Levels" },
    { href: "#traffic",       icon: "🚦", label: "Traffic" },
    { href: "#location",      icon: "📍", label: "My Location" },
    { href: "#interpolation", icon: "🗺️", label: "Air Quality Map" },
    { href: "#predictions",   icon: "🔮", label: "Forecast" },
  ];

  const m3Links: NavItem[] = [
    { href: "#trend",      icon: "📈", label: "AQI Trend" },
    { href: "#m3-map",     icon: "🗺️", label: "AQI Map" },
    { href: "#m3-alerts",  icon: "🚨", label: "Live Alerts" },
    { href: "#m3-routes",  icon: "🛣️", label: "Route Planner" },
    { href: "#m3-forecast",icon: "🔮", label: "Forecast" },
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
        <Link
          to="/"
          className={`nav-link${isDash ? " active" : ""}`}
        >
          <span className="nav-link-icon">🏠</span>
          Dashboard
        </Link>

        {/* Alerts & Forecast */}
        <Link
          to="/alerts-forecast"
          className={`nav-link${isM3 ? " active" : ""}`}
        >
          <span className="nav-link-icon">🚨</span>
          Alerts & Forecast
        </Link>

        <div className="sidebar-divider" />

        {/* Section-specific links */}
        {activeLinks.map((item) =>
          item.href ? (
            <a key={item.label} href={item.href} className="nav-link">
              <span className="nav-link-icon">{item.icon}</span>
              {item.label}
            </a>
          ) : (
            <Link key={item.label} to={item.to!} className="nav-link">
              <span className="nav-link-icon">{item.icon}</span>
              {item.label}
            </Link>
          )
        )}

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

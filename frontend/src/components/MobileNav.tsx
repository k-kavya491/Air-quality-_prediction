/**
 * Mobile Bottom Navigation Bar
 * Shows on screens < 768px, replaces the sidebar.
 */
import { Link, useLocation } from "react-router-dom";
import { useAppContext } from "../services/appContext";

export default function MobileNav() {
  const location = useLocation();
  const { activeTab, setActiveTab } = useAppContext();
  const path = location.pathname;

  const items = [
    { to: "/",                icon: "🏠", label: "Home",     active: path === "/" },
    { to: "/alerts-forecast", icon: "🚨", label: "Alerts",   active: path === "/alerts-forecast" },
    { to: "/profile",         icon: "👤", label: "Profile",  active: path === "/profile" },
    { to: "/settings",        icon: "⚙️", label: "Settings", active: path === "/settings" },
  ];

  return (
    <nav className="mobile-nav">
      {items.map((item) => (
        <Link
          key={item.to}
          to={item.to}
          className={`mobile-nav-item${item.active ? " mobile-nav-active" : ""}`}
        >
          <span className="mobile-nav-icon">{item.icon}</span>
          <span className="mobile-nav-label">{item.label}</span>
        </Link>
      ))}
    </nav>
  );
}

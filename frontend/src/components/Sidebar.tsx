import { Link } from "react-router-dom";

interface SidebarLink {
  href: string;
  icon: string;
  label: string;
}

const links: SidebarLink[] = [
  { href: "#stations",      icon: "📊", label: "Air Quality" },
  { href: "#categories",    icon: "🎨", label: "Categories" },
  { href: "#weather",       icon: "🌤️", label: "Weather" },
  { href: "#pollutants",    icon: "🧪", label: "Pollution Levels" },
  { href: "#traffic",       icon: "🚦", label: "Traffic" },
  { href: "#location",      icon: "📍", label: "My Location" },
  { href: "#interpolation", icon: "🗺️", label: "Air Quality Map" },
  { href: "#route",         icon: "🛣️", label: "Route Planner" },
  { href: "#predictions",   icon: "🔮", label: "Forecast" },
];

export default function Sidebar() {
  return (
    <nav className="sidebar">
      <Link to="/" className="nav-link">
        🌿 Dashboard
      </Link>

      {links.map((link) => (
        <a key={link.href} href={link.href} className="nav-link">
          {link.icon} {link.label}
        </a>
      ))}

      <Link to="/profile" className="nav-link">
        👤 My Profile
      </Link>
    </nav>
  );
}

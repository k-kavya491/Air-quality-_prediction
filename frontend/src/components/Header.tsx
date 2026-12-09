import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getUser } from "../services/api";

interface HeaderProps {
  status: string;
}

export default function Header({ status: _ }: HeaderProps) {
  const navigate = useNavigate();
  const userId = sessionStorage.getItem("airsenseUserId");
  const [userName, setUserName] = useState<string | null>(null);

  useEffect(() => {
    if (!userId) return;
    getUser(Number(userId))
      .then((res) => setUserName(res.data.name))
      .catch(() => {});
  }, [userId]);

  const initials = userName
    ? userName.split(" ").map((w) => w[0]).join("").toUpperCase().slice(0, 2)
    : "?";

  const handleLogout = () => {
    sessionStorage.removeItem("airsenseUserId");
    navigate("/login", { replace: true });
  };

  return (
    <header className="header">
      {/* City selector / breadcrumb area */}
      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
        <span style={{ fontSize: 16, color: "var(--accent)" }}>📍</span>
        <span style={{ fontWeight: 600, fontSize: 15, color: "var(--text)" }}>
          Visakhapatnam
        </span>
        <span style={{ color: "var(--muted)", fontSize: 12 }}>▾</span>
      </div>

      {/* Right side */}
      <div className="header-right">
        {/* Notification bell */}
        <div style={{ position: "relative", cursor: "pointer" }}>
          <span style={{ fontSize: 20 }}>🔔</span>
        </div>

        {/* User avatar linking to profile */}
        <Link to="/profile" style={{ textDecoration: "none" }}>
          <div className="avatar" title={userName ?? "Profile"}>
            {initials}
          </div>
        </Link>

        {/* Logout */}
        <button
          onClick={handleLogout}
          style={{
            background: "transparent",
            border: "1px solid var(--border)",
            color: "var(--muted)",
            borderRadius: 6,
            padding: "5px 12px",
            cursor: "pointer",
            fontSize: "12px",
            fontWeight: 600,
          }}
        >
          Logout
        </button>
      </div>
    </header>
  );
}

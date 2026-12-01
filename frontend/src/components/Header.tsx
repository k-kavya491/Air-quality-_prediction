import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getUser } from "../services/api";

interface HeaderProps {
  status: string;
}

export default function Header({ status }: HeaderProps) {
  const navigate = useNavigate();
  const userId = sessionStorage.getItem("airsenseUserId");
  const [userName, setUserName] = useState<string | null>(null);

  useEffect(() => {
    if (!userId) return;
    getUser(Number(userId))
      .then((res) => setUserName(res.data.name))
      .catch(() => { /* silently ignore — user name is decorative */ });
  }, [userId]);

  const handleLogout = () => {
    sessionStorage.removeItem("airsenseUserId");
    navigate("/login", { replace: true });
  };

  const initials = userName
    ? userName.split(" ").map((w) => w[0]).join("").toUpperCase().slice(0, 2)
    : "?";

  return (
    <header className="header">
      <div className="brand">🌿 AirSense</div>

      <div className="header-right">
        {userName && (
          <span style={{ fontSize: "0.84rem", color: "rgba(255,255,255,0.85)" }}>
            {userName}
          </span>
        )}

        <Link to="/profile" style={{ textDecoration: "none" }}>
          <div
            className="avatar"
            title={userName ?? "Profile"}
            style={{ cursor: "pointer" }}
          >
            {initials}
          </div>
        </Link>

        <button
          type="button"
          onClick={handleLogout}
          style={{
            background: "transparent",
            border: "1px solid rgba(255,255,255,0.3)",
            color: "#fff",
            borderRadius: 6,
            padding: "5px 12px",
            cursor: "pointer",
            fontSize: "0.82rem",
          }}
        >
          Logout
        </button>
      </div>
    </header>
  );
}

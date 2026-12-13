import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getUser } from "../services/api";
import AlertInbox from "./AlertInbox";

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
      {/* Title */}
      <div style={{ fontWeight: 700, fontSize: 16, color: "#ffffff" }}>
        Air Quality Dashboard
      </div>

      {/* Right side */}
      <div className="header-right">
        {userName && (
          <span className="header-username" style={{ fontSize: 13, color: "rgba(255,255,255,0.8)" }}>{userName}</span>
        )}

        {/* Alert inbox bell */}
        <AlertInbox />

        <Link to="/profile" style={{ textDecoration: "none" }}>
          <div className="avatar" title={userName ?? "Profile"}>
            {initials}
          </div>
        </Link>

        <button
          onClick={handleLogout}
          className="header-logout"
          style={{
            background: "transparent",
            border: "1px solid rgba(255,255,255,0.3)",
            color: "rgba(255,255,255,0.85)",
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

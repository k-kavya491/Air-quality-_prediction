import { Link } from "react-router-dom";

export default function NotFound() {
  return (
    <div className="auth-page">
      <div className="auth-card" style={{ textAlign: "center" }}>
        <p style={{ fontSize: 64, margin: "0 0 8px" }}>🌫️</p>
        <h1 style={{ fontSize: 28, margin: "0 0 8px" }}>404 — Page not found</h1>
        <p className="subtitle" style={{ marginBottom: 24 }}>
          The page you're looking for doesn't exist or has moved.
        </p>
        <Link to="/">
          <button className="btn">← Back to Dashboard</button>
        </Link>
      </div>
    </div>
  );
}

import { useEffect, useState, useCallback } from "react";
import { Routes, Route, Navigate, useLocation } from "react-router-dom";

import { getHealth } from "./services/api";
import { AppProvider } from "./services/appContext";
import Header from "./components/Header";
import Sidebar from "./components/Sidebar";
import MobileNav from "./components/MobileNav";
import Dashboard from "./pages/Dashboard";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Profile from "./pages/Profile";
import Settings from "./pages/Settings";
import NotFound from "./pages/NotFound";
import Milestone3 from "./pages/Milestone3";

// ── Backend readiness screen ───────────────────────────────────────────────

function BackendLoading({ attempt }: { attempt: number }) {
  return (
    <div style={{
      minHeight: "100vh",
      background: "var(--bg)",
      display: "flex",
      flexDirection: "column",
      alignItems: "center",
      justifyContent: "center",
      gap: 16,
      fontFamily: "'Segoe UI', Arial, sans-serif",
      color: "var(--text)",
    }}>
      <div style={{ fontSize: 48 }}>🌿</div>
      <h2 style={{ margin: 0, fontSize: 22, fontWeight: 700 }}>AirSense</h2>
      <p style={{ margin: 0, color: "var(--muted)", fontSize: 15 }}>
        {attempt < 3
          ? "Connecting to server…"
          : "Server is starting up, please wait…"}
      </p>
      {/* Animated dots */}
      <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
        {[0, 1, 2].map((i) => (
          <div key={i} style={{
            width: 10, height: 10, borderRadius: "50%",
            background: "#059669",
            animation: `pulse 1.2s ease-in-out ${i * 0.2}s infinite`,
            opacity: 0.3,
          }} />
        ))}
      </div>
      {attempt >= 6 && (
        <p style={{ margin: "12px 0 0", color: "#ef4444", fontSize: 13 }}>
          Taking longer than usual — make sure the backend is running on port 8000.
        </p>
      )}
      <style>{`
        @keyframes pulse {
          0%, 100% { opacity: 0.2; transform: scale(0.8); }
          50% { opacity: 1; transform: scale(1.1); }
        }
      `}</style>
    </div>
  );
}

// ── Layout wrapper ─────────────────────────────────────────────────────────

function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="app">
      <Sidebar />
      <Header status="" />
      <main className="main">{children}</main>
      <MobileNav />
    </div>
  );
}

// ── Root App ───────────────────────────────────────────────────────────────

export default function App() {
  const [backendReady, setBackendReady] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useLocation(); // re-render on route change

  const checkBackend = useCallback(() => {
    getHealth()
      .then(() => setBackendReady(true))
      .catch(() => {
        setAttempt((a) => a + 1);
        // Retry every 3 seconds until backend answers
        setTimeout(checkBackend, 3000);
      });
  }, []);

  useEffect(() => {
    checkBackend();
  }, [checkBackend]);

  if (!backendReady) {
    return <BackendLoading attempt={attempt} />;
  }

  const userId = sessionStorage.getItem("airsenseUserId");

  return (
    <AppProvider>
      <Routes>
        <Route path="/login"    element={<Login />} />
        <Route path="/register" element={<Register />} />

        <Route path="/" element={
          userId ? <AppLayout><Dashboard /></AppLayout> : <Navigate to="/login" replace />
        } />
        <Route path="/alerts-forecast" element={
          userId ? <AppLayout><Milestone3 /></AppLayout> : <Navigate to="/login" replace />
        } />
        <Route path="/profile" element={
          userId ? <AppLayout><Profile /></AppLayout> : <Navigate to="/login" replace />
        } />
        <Route path="/settings" element={
          userId ? <AppLayout><Settings /></AppLayout> : <Navigate to="/login" replace />
        } />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppProvider>
  );
}



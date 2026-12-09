/**
 * Alert Panel — Milestone 3
 *
 * - Checks current AQI against user threshold
 * - Shows alert banner with health advice and short action
 * - Requests FCM permission and stores token for push notifications
 * - Triggers in-app toast alerts for foreground FCM messages
 */

import { useEffect, useState, useCallback } from "react";
import { checkAqiAlert } from "../services/api";
import type { AlertCheckResponse } from "../services/api";
import { initFCM, onFCMMessage, fcmIsConfigured } from "../services/firebase";
import { saveFCMToken } from "../services/api";

interface AlertPanelProps {
  lat: number;
  lon: number;
  userId: number | null;
  cityLabel?: string;
}

function alertBg(level: string): string {
  if (level === "danger")  return "rgba(239,68,68,0.08)";
  if (level === "warning") return "rgba(249,115,22,0.08)";
  return "rgba(34,197,94,0.08)";
}

function alertBorder(level: string): string {
  if (level === "danger")  return "#ef4444";
  if (level === "warning") return "#f97316";
  return "#22c55e";
}

function alertIcon(level: string): string {
  if (level === "danger")  return "🚨";
  if (level === "warning") return "⚠️";
  return "✅";
}

export default function AlertPanel({ lat, lon, userId, cityLabel }: AlertPanelProps) {
  const [alert, setAlert] = useState<AlertCheckResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [fcmStatus, setFcmStatus] = useState<"idle" | "granted" | "denied" | "unsupported">("idle");
  const [toast, setToast] = useState<string | null>(null);

  // Check AQI alert
  const checkAlert = useCallback(() => {
    setLoading(true);
    setError(null);
    checkAqiAlert({ lat, lon, user_id: userId ?? undefined })
      .then((res) => setAlert(res.data))
      .catch(() => setError("Could not check air quality alert."))
      .finally(() => setLoading(false));
  }, [lat, lon, userId]);

  useEffect(() => {
    checkAlert();
    // Auto-refresh every 10 minutes
    const id = setInterval(checkAlert, 10 * 60 * 1000);
    return () => clearInterval(id);
  }, [checkAlert]);

  // FCM setup
  useEffect(() => {
    if (!fcmIsConfigured) {
      setFcmStatus("unsupported");
      return;
    }

    initFCM().then((token) => {
      if (!token) {
        setFcmStatus("denied");
        return;
      }
      setFcmStatus("granted");
      // Save token to backend
      if (userId) {
        saveFCMToken({ user_id: userId, token }).catch(() => {});
      }
    });

    // Listen for foreground messages
    const unsub = onFCMMessage((payload) => {
      const msg = payload.notification?.body ?? "New air quality alert";
      setToast(msg);
      setTimeout(() => setToast(null), 6000);
    });

    return unsub;
  }, [userId]);

  // Toast dismiss
  const dismissToast = () => setToast(null);

  return (
    <div>
      {/* FCM toast */}
      {toast && (
        <div
          onClick={dismissToast}
          style={{
            position: "fixed", top: 76, right: 20, zIndex: 9999,
            background: "var(--green-dark)", color: "#fff",
            padding: "12px 18px", borderRadius: 10,
            boxShadow: "0 4px 20px rgba(0,0,0,0.25)",
            maxWidth: 320, cursor: "pointer", fontSize: 14,
            borderLeft: "4px solid var(--green-mid)",
          }}
        >
          🔔 {toast}
          <span style={{ float: "right", opacity: 0.6, marginLeft: 12 }}>✕</span>
        </div>
      )}

      {/* Loading */}
      {loading && <p className="placeholder">Checking air quality…</p>}
      {error && <p className="status-line">ℹ️ {error}</p>}

      {/* Main alert card */}
      {alert && (
        <div style={{
          padding: "16px 20px",
          borderRadius: 10,
          backgroundColor: alertBg(alert.alert_level),
          border: `1.5px solid ${alertBorder(alert.alert_level)}`,
          marginBottom: 16,
        }}>
          {/* Header row */}
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 8 }}>
            <span style={{ fontSize: 24 }}>{alertIcon(alert.alert_level)}</span>
            <div>
              <p style={{ margin: 0, fontWeight: 700, color: alert.color, fontSize: 18 }}>
                AQI {alert.aqi} — {alert.category}
              </p>
              <p style={{ margin: 0, fontSize: 12, color: "var(--muted)" }}>
                {cityLabel ?? "Current location"} · Your threshold: AQI {alert.threshold}
              </p>
            </div>
            <div style={{
              marginLeft: "auto", fontSize: 11, fontWeight: 600,
              padding: "3px 10px", borderRadius: 20,
              background: alertBorder(alert.alert_level),
              color: "#fff",
            }}>
              {alert.alert_triggered ? "ALERT ACTIVE" : "ALL CLEAR"}
            </div>
          </div>

          {/* Short advice */}
          <p style={{ margin: "0 0 10px", fontWeight: 600, fontSize: 15, color: "var(--text)" }}>
            💡 {alert.short_advice}
          </p>

          {/* Health message */}
          <p style={{ margin: "0 0 6px", fontSize: 14, color: "var(--text)" }}>
            {alert.health_message}
          </p>
          <p style={{ margin: "0 0 10px", fontSize: 13, color: "var(--muted)" }}>
            Sensitive groups: {alert.sensitive_message}
          </p>

          {/* Actions */}
          <ul style={{ margin: 0, paddingLeft: 20, fontSize: 13, color: "var(--muted)", lineHeight: 1.8 }}>
            {alert.recommended_actions.map((a, i) => <li key={i}>{a}</li>)}
          </ul>

          {/* Refresh button */}
          <button
            onClick={checkAlert}
            className="btn btn-ghost"
            style={{ marginTop: 12, fontSize: 12, padding: "4px 14px" }}
          >
            🔄 Refresh
          </button>
        </div>
      )}

      {/* FCM notification status */}
      <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 12, color: "var(--muted)" }}>
        {fcmStatus === "granted" && (
          <span style={{ color: "#22c55e" }}>🔔 Push notifications enabled</span>
        )}
        {fcmStatus === "denied" && (
          <span style={{ color: "#ef4444" }}>🔕 Push notifications blocked — allow in browser settings</span>
        )}
        {fcmStatus === "unsupported" && (
          <span>🔕 Push notifications not configured</span>
        )}
        {fcmStatus === "idle" && (
          <span>Requesting notification permission…</span>
        )}
      </div>
    </div>
  );
}


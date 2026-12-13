/**
 * Alert Panel — Milestone 3
 *
 * - Checks current AQI against user threshold
 * - Shows alert banner with health advice and short action
 * - Requests FCM permission and stores token for push notifications
 * - Triggers in-app toast alerts for foreground FCM messages
 */

import { useEffect, useState, useCallback } from "react";
import { checkAqiAlert, saveFCMToken, getUser, getAlertInbox } from "../services/api";
import type { AlertCheckResponse } from "../services/api";
import { initFCM, onFCMMessage, fcmIsConfigured } from "../services/firebase";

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
  const [notifPermission, setNotifPermission] = useState<NotificationPermission | null>(null);
  const [userEmail, setUserEmail] = useState<string | null>(null);

  // Load user email and check notification permission
  useEffect(() => {
    if (userId) {
      getUser(Number(userId)).then((r) => setUserEmail(r.data.email)).catch(() => {});
    }
    if ("Notification" in window) {
      setNotifPermission(Notification.permission);
    }
  }, [userId]);

  async function requestPushPermission() {
    if (!("Notification" in window)) return;
    const perm = await Notification.requestPermission();
    setNotifPermission(perm);
    if (perm === "granted") {
      // Show a test notification
      new Notification("AirSense Alerts Enabled", {
        body: "You will now receive air quality alerts for your location.",
        icon: "/favicon.ico",
      });
      setFcmStatus("granted");
    }
  }
  const checkAlert = useCallback(() => {
    setLoading(true);
    setError(null);
    checkAqiAlert({ lat, lon, user_id: userId ?? undefined })
      .then((res) => {
        setAlert(res.data);
        // If alert triggered, force a window event so AlertInbox re-polls immediately
        if (res.data.alert_triggered) {
          window.dispatchEvent(new CustomEvent("aqi-alert-triggered"));
        }
      })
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
      if (userId) {
        saveFCMToken({ user_id: userId, token }).catch(() => {});
      }
    });

    const unsub = onFCMMessage((payload) => {
      const msg = (payload as { notification?: { body?: string } }).notification?.body ?? "New air quality alert";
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
      <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 12, fontSize: 12, marginTop: 12, padding: "10px 14px", background: "var(--bg)", borderRadius: 8, border: "1px solid var(--border)" }}>
        <div>
          <span style={{ fontWeight: 600, color: "var(--text)" }}>🔔 In-app alerts:</span>
          <span style={{ color: "var(--muted)", marginLeft: 6 }}>Automatic — check the bell icon in the header</span>
        </div>

        {/* Push notification button */}
        {notifPermission !== "granted" ? (
          <button className="btn btn-sm" onClick={requestPushPermission} style={{ background: "#059669" }}>
            Enable Browser Notifications
          </button>
        ) : (
          <span style={{ color: "#22c55e", fontWeight: 600 }}>✅ Browser notifications enabled</span>
        )}

        {/* Email display */}
        {userEmail && (
          <span style={{ color: "var(--muted)" }}>
            📧 <strong style={{ color: "var(--text)" }}>{userEmail}</strong>
            <span style={{ color: "var(--muted)", marginLeft: 4 }}>(configure SMTP in Settings for email alerts)</span>
          </span>
        )}
      </div>
    </div>
  );
}


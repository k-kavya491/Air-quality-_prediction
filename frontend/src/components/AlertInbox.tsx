/**
 * Alert Inbox — automated in-app notifications
 * Polls /api/alerts/inbox every 30s, shows bell icon with unread count,
 * dropdown with full alert history. No email/Firebase setup needed.
 */

import { useEffect, useState, useRef } from "react";
import { getAlertInbox, markAlertsRead, clearAlertInbox } from "../services/api";

interface AlertItem {
  id: string;
  aqi: number;
  category: string;
  color: string;
  short_advice: string;
  health_message: string;
  alert_level: "warning" | "danger" | "none";
  timestamp: string;
  read: boolean;
}

function timeAgo(iso: string): string {
  const diff = Math.floor((Date.now() - new Date(iso).getTime()) / 1000);
  if (diff < 60)  return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return new Date(iso).toLocaleDateString();
}

export default function AlertInbox() {
  const [alerts, setAlerts]   = useState<AlertItem[]>([]);
  const [unread, setUnread]   = useState(0);
  const [open, setOpen]       = useState(false);
  const dropdownRef           = useRef<HTMLDivElement>(null);
  const userId = sessionStorage.getItem("airsenseUserId");

  // Poll inbox every 30 seconds + immediately on alert trigger
  useEffect(() => {
    if (!userId) return;
    const uid = Number(userId);

    function poll() {
      getAlertInbox(uid)
        .then((r) => {
          const data = r.data as { alerts: AlertItem[]; unread: number };
          setAlerts(data.alerts ?? []);
          setUnread(data.unread ?? 0);
        })
        .catch(() => {});
    }

    poll(); // immediate on mount
    const id = setInterval(poll, 30_000);

    // Listen for immediate trigger from AlertPanel
    window.addEventListener("aqi-alert-triggered", poll);

    return () => {
      clearInterval(id);
      window.removeEventListener("aqi-alert-triggered", poll);
    };
  }, [userId]);

  // Close dropdown on outside click
  useEffect(() => {
    function handler(e: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  function openInbox() {
    setOpen((o) => !o);
    // Mark all as read when opening
    if (!open && userId && unread > 0) {
      const unreadIds = alerts.filter((a) => !a.read).map((a) => a.id);
      markAlertsRead(Number(userId), unreadIds)
        .then(() => {
          setAlerts((prev) => prev.map((a) => ({ ...a, read: true })));
          setUnread(0);
        })
        .catch(() => {});
    }
  }

  function clearAll() {
    if (!userId) return;
    clearAlertInbox(Number(userId))
      .then(() => { setAlerts([]); setUnread(0); setOpen(false); })
      .catch(() => {});
  }

  return (
    <div ref={dropdownRef} style={{ position: "relative" }}>
      {/* Bell button */}
      <button
        onClick={openInbox}
        style={{
          background: "transparent", border: "none", cursor: "pointer",
          position: "relative", padding: "4px 8px", fontSize: 20,
          color: "#fff",
        }}
        title="Alert notifications"
      >
        🔔
        {unread > 0 && (
          <span style={{
            position: "absolute", top: 0, right: 0,
            background: "#ef4444", color: "#fff",
            borderRadius: "50%", width: 18, height: 18,
            fontSize: 11, fontWeight: 700,
            display: "flex", alignItems: "center", justifyContent: "center",
            animation: "scaleIn 0.3s ease",
          }}>
            {unread > 9 ? "9+" : unread}
          </span>
        )}
      </button>

      {/* Dropdown */}
      {open && (
        <div className="alert-inbox-dropdown" style={{
          position: "absolute", top: "calc(100% + 8px)", right: 0,
          width: 360, maxHeight: 480, overflowY: "auto",
          background: "var(--white)", border: "1.5px solid #064e3b",
          borderRadius: 12, boxShadow: "0 8px 24px rgba(0,0,0,0.15)",
          zIndex: 2000, animation: "fadeIn 0.2s ease",
        }}>
          {/* Header */}
          <div style={{
            padding: "12px 16px", borderBottom: "1px solid var(--border)",
            display: "flex", alignItems: "center", justifyContent: "space-between",
          }}>
            <span style={{ fontWeight: 700, fontSize: 14, color: "var(--text)" }}>
              🔔 Alert Notifications
            </span>
            {alerts.length > 0 && (
              <button
                onClick={clearAll}
                style={{ background: "none", border: "none", cursor: "pointer", fontSize: 11, color: "#ef4444", fontWeight: 600 }}
              >
                Clear all
              </button>
            )}
          </div>

          {/* Alert list */}
          {alerts.length === 0 ? (
            <div style={{ padding: "24px 16px", textAlign: "center", color: "var(--muted)", fontSize: 13 }}>
              <div style={{ fontSize: 32, marginBottom: 8 }}>✅</div>
              No alerts — air quality is within your threshold.
            </div>
          ) : (
            alerts.map((alert) => (
              <div key={alert.id} style={{
                padding: "12px 16px",
                borderBottom: "1px solid var(--border)",
                background: alert.read ? "transparent" : (alert.color + "0d"),
                borderLeft: `3px solid ${alert.color}`,
                transition: "background 0.2s",
              }}>
                <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 8 }}>
                  <div style={{ flex: 1 }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 4 }}>
                      <span style={{
                        fontSize: 11, fontWeight: 700, padding: "2px 8px",
                        borderRadius: 999, background: alert.color + "22", color: alert.color,
                      }}>
                        AQI {alert.aqi} — {alert.category}
                      </span>
                      {!alert.read && (
                        <span style={{ width: 7, height: 7, borderRadius: "50%", background: "#ef4444", display: "inline-block", flexShrink: 0 }} />
                      )}
                    </div>
                    <p style={{ margin: "0 0 3px", fontSize: 13, color: "var(--text)", fontWeight: 500 }}>
                      💡 {alert.short_advice}
                    </p>
                    <p style={{ margin: 0, fontSize: 11, color: "var(--muted)" }}>
                      {timeAgo(alert.timestamp)}
                    </p>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}

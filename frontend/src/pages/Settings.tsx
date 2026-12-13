/**
 * Settings Page — System Settings
 */

import { useState, useEffect } from "react";
import { loadSettings, saveSettings, applyDarkMode, type AppSettings } from "../services/settings";
import { getCities } from "../services/api";
import type { City } from "../services/api";

function SegmentedControl({
  options, value, onChange,
}: {
  options: { value: string; label: string }[];
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <div style={{ display: "flex", borderRadius: 8, overflow: "hidden", border: "1px solid #064e3b" }}>
      {options.map((opt) => (
        <button key={opt.value} onClick={() => onChange(opt.value)} style={{
          padding: "7px 16px", border: "none", cursor: "pointer",
          fontWeight: 600, fontSize: 13,
          background: value === opt.value ? "#059669" : "transparent",
          color: value === opt.value ? "#fff" : "#059669",
          transition: "all 0.2s",
        }}>
          {opt.label}
        </button>
      ))}
    </div>
  );
}

export default function Settings() {
  const [settings, setSettings] = useState<AppSettings>(loadSettings);
  const [cities, setCities] = useState<City[]>([]);
  const [saved, setSaved] = useState(false);
  const [testEmailStatus, setTestEmailStatus] = useState<"idle"|"sending"|"sent"|"failed">("idle");

  useEffect(() => {
    getCities().then((r) => setCities(r.data)).catch(() => {});
  }, []);

  function update<K extends keyof AppSettings>(key: K, value: AppSettings[K]) {
    setSettings((prev) => {
      const next = { ...prev, [key]: value };
      saveSettings(next);
      if (key === "darkMode") applyDarkMode(value as boolean);
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
      return next;
    });
  }

  async function sendTestEmail() {
    const userId = sessionStorage.getItem("airsenseUserId");
    if (!userId) return;
    setTestEmailStatus("sending");
    try {
      const res = await fetch(`http://localhost:8000/api/alerts/check`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ lat: 17.6868, lon: 83.2185, user_id: Number(userId) }),
      });
      if (res.ok) setTestEmailStatus("sent");
      else setTestEmailStatus("failed");
    } catch {
      setTestEmailStatus("failed");
    }
    setTimeout(() => setTestEmailStatus("idle"), 4000);
  }

  const card = {
    background: "var(--white)", border: "1.5px solid #064e3b",
    borderRadius: 12, padding: "22px 24px",
  };
  const row = {
    display: "flex", alignItems: "center",
    justifyContent: "space-between", flexWrap: "wrap" as const,
    gap: 12, padding: "14px 0", borderBottom: "1px solid var(--border)",
  };
  const lbl = { maxWidth: 340 };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>

      {/* Header */}
      <div style={{ ...card, background: "linear-gradient(135deg, #064e3b, #059669)", border: "none" }}>
        <h1 style={{ margin: 0, fontSize: 22, fontWeight: 700, color: "#fff" }}>⚙️ System Settings</h1>
        <p style={{ margin: "4px 0 0", fontSize: 13, color: "rgba(255,255,255,0.75)" }}>
          Display preferences, AQI standards, data refresh and notification settings
        </p>
      </div>

      {saved && (
        <div className="fade-in" style={{ padding: "8px 16px", background: "#dcfce7", border: "1px solid #22c55e", borderRadius: 8, fontSize: 13, color: "#166534" }}>
          ✅ Settings saved
        </div>
      )}

      {/* Two-column: Display + Location */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>

        {/* Display & Measurement */}
        <div style={card}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
            <span style={{ fontSize: 20 }}>☀️</span>
            <h2 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: "var(--text)" }}>Display & Measurement</h2>
          </div>
          <p style={{ margin: "0 0 12px", fontSize: 12, color: "var(--muted)" }}>Theme and regional AQI calculation standards</p>

          <div style={row}>
            <div style={lbl}>
              <div style={{ fontWeight: 600, fontSize: 14, color: "var(--text)" }}>Theme Mode</div>
              <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 2 }}>Switch between Light and Dark view</div>
            </div>
            <SegmentedControl
              options={[{ value: "light", label: "☀️ Light" }, { value: "dark", label: "🌙 Dark" }]}
              value={settings.darkMode ? "dark" : "light"}
              onChange={(v) => update("darkMode", v === "dark")}
            />
          </div>

          <div style={row}>
            <div style={lbl}>
              <div style={{ fontWeight: 600, fontSize: 14, color: "var(--text)" }}>AQI Standard</div>
              <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 2 }}>India CPCB (NAQI) is recommended for Indian cities</div>
            </div>
            <SegmentedControl
              options={[{ value: "india_cpcb", label: "India CPCB" }, { value: "us_epa", label: "US EPA" }]}
              value={settings.aqiStandard}
              onChange={(v) => update("aqiStandard", v as "india_cpcb" | "us_epa")}
            />
          </div>

          <div style={{ ...row, borderBottom: "none" }}>
            <div style={lbl}>
              <div style={{ fontWeight: 600, fontSize: 14, color: "var(--text)" }}>Temperature Unit</div>
              <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 2 }}>Used across weather readings</div>
            </div>
            <SegmentedControl
              options={[{ value: "celsius", label: "°C (Metric)" }, { value: "fahrenheit", label: "°F (Imperial)" }]}
              value={settings.tempUnit}
              onChange={(v) => update("tempUnit", v as "celsius" | "fahrenheit")}
            />
          </div>
        </div>

        {/* Location & Data Sync */}
        <div style={card}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
            <span style={{ fontSize: 20 }}>📍</span>
            <h2 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: "var(--text)" }}>Location & Data Sync</h2>
          </div>
          <p style={{ margin: "0 0 12px", fontSize: 12, color: "var(--muted)" }}>Default city and auto-refresh frequency</p>

          <div style={row}>
            <div style={lbl}>
              <div style={{ fontWeight: 600, fontSize: 14, color: "var(--text)" }}>Default City</div>
              <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 2 }}>City shown when dashboard opens</div>
            </div>
            <select className="select" value={settings.defaultCity}
              onChange={(e) => update("defaultCity", e.target.value)} style={{ minWidth: 140 }}>
              {cities.length === 0 && <option value={settings.defaultCity}>{settings.defaultCity}</option>}
              {cities.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
            </select>
          </div>

          <div style={{ ...row, borderBottom: "none" }}>
            <div style={lbl}>
              <div style={{ fontWeight: 600, fontSize: 14, color: "var(--text)" }}>Auto-Refresh Interval</div>
              <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 2 }}>How often to pull live AQI data</div>
            </div>
            <select className="select" value={settings.autoRefreshInterval}
              onChange={(e) => update("autoRefreshInterval", Number(e.target.value))} style={{ minWidth: 140 }}>
              <option value={60}>Every 1 min</option>
              <option value={120}>Every 2 min</option>
              <option value={300}>Every 5 min</option>
              <option value={600}>Every 10 min</option>
            </select>
          </div>
        </div>
      </div>

      {/* Email Notifications */}
      <div style={card}>
        <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
          <span style={{ fontSize: 20 }}>📧</span>
          <h2 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: "var(--text)" }}>Email Alert Notifications</h2>
        </div>
        <p style={{ margin: "0 0 16px", fontSize: 12, color: "var(--muted)" }}>
          Get an email when AQI exceeds your personal threshold. Enable in <strong>My Profile → Notification Preferences → Email notifications</strong>.
        </p>

        {/* Setup instructions */}
        <div style={{ background: "var(--bg)", borderRadius: 8, padding: "14px 16px", border: "1px solid var(--border)", marginBottom: 16 }}>
          <div style={{ fontWeight: 600, fontSize: 13, color: "var(--text)", marginBottom: 8 }}>⚙️ Setup Email (backend/.env)</div>
          <div style={{ fontFamily: "monospace", fontSize: 12, color: "var(--muted)", lineHeight: 1.9 }}>
            <div>SMTP_HOST=smtp.gmail.com</div>
            <div>SMTP_PORT=587</div>
            <div style={{ color: "#059669" }}>SMTP_USER=<span style={{ color: "var(--text)" }}>your.gmail@gmail.com</span></div>
            <div style={{ color: "#059669" }}>SMTP_PASSWORD=<span style={{ color: "var(--text)" }}>your-app-password</span></div>
            <div>ALERT_FROM_EMAIL=noreply@airsense.app</div>
          </div>
          <p style={{ margin: "10px 0 0", fontSize: 12, color: "var(--muted)" }}>
            Use a <strong>Gmail App Password</strong> (not your main password).{" "}
            <a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noreferrer" style={{ color: "#059669" }}>
              Create one here →
            </a>
          </p>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
          <button
            className="btn btn-sm"
            onClick={sendTestEmail}
            disabled={testEmailStatus === "sending"}
            style={{ background: "#059669", minWidth: 160 }}
          >
            {testEmailStatus === "idle"    && "📧 Send Test Alert Email"}
            {testEmailStatus === "sending" && "⏳ Sending…"}
            {testEmailStatus === "sent"    && "✅ Email sent!"}
            {testEmailStatus === "failed"  && "❌ Failed — check SMTP config"}
          </button>
          <span style={{ fontSize: 12, color: "var(--muted)" }}>
            Sends a test alert to your registered email address
          </span>
        </div>
      </div>

      {/* App Info */}
      <div style={card}>
        <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12 }}>
          <span style={{ fontSize: 20 }}>🔒</span>
          <h2 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: "var(--text)" }}>App Info</h2>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 0, border: "1px solid var(--border)", borderRadius: 8, overflow: "hidden", marginBottom: 16 }}>
          {[
            { label: "App Version",        value: "AirSense v1.0" },
            { label: "Privacy & Storage",  value: "Local Only" },
            { label: "Data Sources",       value: "WAQI & OpenAQ" },
          ].map((item, i) => (
            <div key={item.label} style={{ padding: "12px 16px", borderRight: i < 2 ? "1px solid var(--border)" : "none" }}>
              <div style={{ fontSize: 11, color: "var(--muted)", fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.5px" }}>{item.label}</div>
              <div style={{ fontSize: 13, fontWeight: 600, color: "var(--text)", marginTop: 4 }}>{item.value}</div>
            </div>
          ))}
        </div>

        <div style={{ display: "flex", gap: 10 }}>
          <button className="btn btn-ghost btn-sm"
            onClick={() => { localStorage.removeItem("airsense_settings"); setSettings(loadSettings()); setSaved(true); setTimeout(() => setSaved(false), 2000); }}
            style={{ color: "#059669", borderColor: "#059669" }}>
            🗑️ Clear Cache
          </button>
          <button className="btn btn-ghost btn-sm"
            onClick={() => { localStorage.clear(); window.location.reload(); }}
            style={{ color: "#ef4444", borderColor: "#ef4444" }}>
            ↩️ Reset Defaults
          </button>
        </div>
      </div>

    </div>
  );
}

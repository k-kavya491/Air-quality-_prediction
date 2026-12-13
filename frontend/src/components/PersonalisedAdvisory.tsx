/**
 * Personalised Advisory Panel — Milestone 3, Task 1
 *
 * Shows personalised travel and activity recommendations based on:
 *   - Current AQI at the user's city
 *   - User's health profile (asthma, elderly, child)
 *
 * Also provides a quick inline profile editor so users can set
 * health sensitivity without navigating to My Profile.
 */

import { useEffect, useState } from "react";
import { getPersonalisedAdvisory, getProfileSummary, updateUserProfile } from "../services/api";
import type { AdvisoryResponse } from "../services/api";
import { Link } from "react-router-dom";

interface Props {
  aqi: number | null;
  cityLabel: string;
}

function aqiColor(aqi: number): string {
  if (aqi <= 50)  return "#22c55e";
  if (aqi <= 100) return "#eab308";
  if (aqi <= 150) return "#f97316";
  if (aqi <= 200) return "#ef4444";
  if (aqi <= 300) return "#a855f7";
  return "#7f1d1d";
}

function activityIcon(level: string): string {
  if (level === "unrestricted") return "🏃";
  if (level === "light_only")   return "🚶";
  return "🏠";
}

function travelIcon(canTravel: boolean): string {
  return canTravel ? "✅" : "🚫";
}

export default function PersonalisedAdvisory({ aqi, cityLabel }: Props) {
  const [advisory, setAdvisory] = useState<AdvisoryResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [profileSummary, setProfileSummary] = useState<string | null>(null);
  const [editOpen, setEditOpen] = useState(false);

  // Quick inline profile state
  const [hasAsthma, setHasAsthma] = useState(false);
  const [isElderly, setIsElderly] = useState(false);
  const [isChild, setIsChild] = useState(false);
  const [saving, setSaving] = useState(false);
  const [profileLoaded, setProfileLoaded] = useState(false);

  const userId = sessionStorage.getItem("airsenseUserId");
  const userIdNum = userId ? Number(userId) : null;

  // Load profile summary and local checkboxes from API
  useEffect(() => {
    if (!userIdNum) return;
    getProfileSummary(userIdNum)
      .then((r) => {
        const d = r.data as {
          summary: string;
          has_asthma?: boolean;
          is_elderly?: boolean;
          is_child?: boolean;
        };
        setProfileSummary(d.summary);
        if (d.has_asthma != null) setHasAsthma(d.has_asthma);
        if (d.is_elderly != null) setIsElderly(d.is_elderly);
        if (d.is_child   != null) setIsChild(d.is_child);
        setProfileLoaded(true);
      })
      .catch(() => setProfileLoaded(true));
  }, [userIdNum]);

  // Fetch advisory whenever AQI or profile changes
  useEffect(() => {
    if (aqi == null || !profileLoaded) return;
    setLoading(true);
    setError(null);

    getPersonalisedAdvisory({
      aqi,
      user_id: userIdNum ?? undefined,
    })
      .then((r) => setAdvisory(r.data))
      .catch(() => setError("Could not load advisory."))
      .finally(() => setLoading(false));
  }, [aqi, userIdNum, profileLoaded]);

  // Save quick profile changes
  async function saveProfile() {
    if (!userIdNum) return;
    setSaving(true);
    try {
      await updateUserProfile(userIdNum, {
        has_asthma: hasAsthma,
        is_elderly: isElderly,
        is_child: isChild,
        alert_enabled: true,
        notify_push: false,
        notify_email: false,
      });
      setEditOpen(false);
      // Refetch advisory with new profile
      if (aqi != null) {
        const r = await getPersonalisedAdvisory({ aqi, user_id: userIdNum });
        setAdvisory(r.data);
        const ps = await getProfileSummary(userIdNum);
        setProfileSummary((ps.data as { summary: string }).summary);
      }
    } catch {
      /* silently ignore */
    } finally {
      setSaving(false);
    }
  }

  if (aqi == null) {
    return <p className="placeholder">Waiting for AQI data…</p>;
  }

  return (
    <div>
      {/* Profile summary banner */}
      <div style={{
        display: "flex", alignItems: "center", justifyContent: "space-between",
        background: "var(--bg)", border: "1px solid var(--border)",
        borderRadius: 8, padding: "10px 14px", marginBottom: 16,
      }}>
        <div>
          <span style={{ fontSize: 11, color: "var(--muted)", fontWeight: 600, textTransform: "uppercase" }}>
            Your Health Profile
          </span>
          <p style={{ margin: "3px 0 0", fontSize: 13, color: "var(--text)" }}>
            {profileSummary ?? "Loading profile…"}
          </p>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <button
            className="btn btn-ghost btn-sm"
            onClick={() => setEditOpen((o) => !o)}
          >
            ✏️ {editOpen ? "Cancel" : "Edit"}
          </button>
          <Link to="/profile">
            <button className="btn btn-ghost btn-sm">Full Profile →</button>
          </Link>
        </div>
      </div>

      {/* Quick inline profile editor */}
      {editOpen && (
        <div style={{
          background: "var(--bg)", border: "1px solid var(--border)",
          borderRadius: 8, padding: "14px 16px", marginBottom: 16,
        }}>
          <p style={{ margin: "0 0 10px", fontWeight: 600, fontSize: 13 }}>
            Health Sensitivity — affects your personal AQI alert threshold
          </p>
          <div style={{ display: "flex", gap: 20, flexWrap: "wrap", marginBottom: 12 }}>
            {[
              { label: "🫁 Asthma / Breathing", val: hasAsthma, set: setHasAsthma },
              { label: "👴 Elderly (65+)",       val: isElderly, set: setIsElderly },
              { label: "🧒 Child (under 12)",    val: isChild,   set: setIsChild },
            ].map((item) => (
              <label key={item.label} style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, cursor: "pointer" }}>
                <input
                  type="checkbox"
                  checked={item.val}
                  onChange={(e) => item.set(e.target.checked)}
                  style={{ accentColor: "var(--accent)", width: 15, height: 15 }}
                />
                {item.label}
              </label>
            ))}
          </div>
          <button className="btn btn-sm" onClick={saveProfile} disabled={saving}>
            {saving ? "Saving…" : "Save Profile"}
          </button>
        </div>
      )}

      {loading && <p className="placeholder">Loading personalised advice…</p>}
      {error && <p className="status-line">{error}</p>}

      {advisory && (
        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>

          {/* Sensitive group info banner — styled as info, not error */}
          {advisory.sensitive_advice && (
            <div style={{
              padding: "10px 14px", borderRadius: 8, marginBottom: 16,
              background: advisory.alert_triggered
                ? "rgba(249,115,22,0.08)"   // orange tint for warning
                : "rgba(5,150,105,0.08)",    // green tint for all clear
              border: `1px solid ${advisory.alert_triggered ? "#f97316" : "#059669"}`,
              fontSize: 13,
              color: "var(--text)",
            }}>
              {advisory.alert_triggered ? "⚠️" : "✅"} {advisory.sensitive_advice}
            </div>
          )}

          {/* Two-column: Travel + Activity */}
          <div className="advisory-grid" style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14 }}>

            {/* Travel advice */}
            <div style={{
              background: "var(--white)", border: "1px solid var(--border)",
              borderRadius: 10, padding: "14px 16px",
              borderTop: `3px solid ${advisory.travel.can_travel ? "#22c55e" : "#ef4444"}`,
            }}>
              <p style={{ margin: "0 0 6px", fontWeight: 700, fontSize: 14 }}>
                {travelIcon(advisory.travel.can_travel)} Travel
              </p>
              <p style={{ margin: "0 0 8px", fontSize: 13, color: "var(--text)" }}>
                {advisory.travel.recommendation}
              </p>
              <p style={{ margin: "0 0 4px", fontSize: 12, color: "var(--muted)" }}>
                🕐 {advisory.travel.best_time}
              </p>
              <p style={{ margin: 0, fontSize: 12, color: "var(--muted)" }}>
                🛣️ {advisory.travel.route_tip}
              </p>
            </div>

            {/* Activity advice */}
            <div style={{
              background: "var(--white)", border: "1px solid var(--border)",
              borderRadius: 10, padding: "14px 16px",
              borderTop: `3px solid ${advisory.activity.outdoor_ok ? "#22c55e" : "#ef4444"}`,
            }}>
              <p style={{ margin: "0 0 6px", fontWeight: 700, fontSize: 14 }}>
                {activityIcon(advisory.activity.activity_level)} Activity
              </p>
              <p style={{ margin: "0 0 8px", fontSize: 13, color: "var(--text)" }}>
                {advisory.activity.specific_advice}
              </p>
              <span style={{
                display: "inline-block", fontSize: 11, fontWeight: 700,
                padding: "2px 10px", borderRadius: 999,
                background: advisory.activity.outdoor_ok ? "#dcfce7" : "#fee2e2",
                color: advisory.activity.outdoor_ok ? "#166534" : "#991b1b",
              }}>
                {advisory.activity.activity_level === "unrestricted" ? "✅ All activities safe"
                  : advisory.activity.activity_level === "light_only" ? "🟡 Light activity only"
                  : "🔴 Stay indoors"}
              </span>
            </div>
          </div>

          {/* Protective measures */}
          <div style={{
            background: "var(--white)", border: "1px solid var(--border)",
            borderRadius: 10, padding: "14px 16px",
          }}>
            <p style={{ margin: "0 0 10px", fontWeight: 700, fontSize: 14 }}>
              🛡️ Protective Measures for {cityLabel}
            </p>
            <ul style={{ margin: 0, paddingLeft: 20, fontSize: 13, lineHeight: 1.9, color: "var(--text)" }}>
              {advisory.protective_measures.map((m, i) => <li key={i}>{m}</li>)}
            </ul>
            {advisory.is_personalised && (
              <p style={{ margin: "10px 0 0", fontSize: 11, color: "var(--muted)" }}>
                ✅ These recommendations are personalised to your health profile.
              </p>
            )}
            {!advisory.is_personalised && (
              <p style={{ margin: "10px 0 0", fontSize: 11, color: "var(--muted)" }}>
                ℹ️ Set your health profile above for personalised recommendations.
              </p>
            )}
          </div>

        </div>
      )}
    </div>
  );
}

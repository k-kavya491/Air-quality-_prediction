import type { ReactNode, CSSProperties } from "react";

interface StatCardProps {
  title: string;
  value: string | number;
  sub: string;
  accent: string;
  icon?: ReactNode;
  badge?: string;
  badgeColor?: string;
}

export default function StatCard({ title, value, sub, accent, icon, badge, badgeColor }: StatCardProps) {
  return (
    <div
      className="stat-card"
      style={{ borderTopColor: accent, borderTopWidth: 3, borderTopStyle: "solid" } as CSSProperties}
    >
      <p className="stat-title">
        {icon && <span style={{ marginRight: 4 }}>{icon}</span>}
        {title}
      </p>

      {/* Value always black */}
      <p className="stat-value" style={{ color: "#111827" }}>
        {value}
      </p>

      {badge && (
        <span
          className="stat-badge"
          style={{
            background: (badgeColor ?? accent) + "22",
            color: badgeColor ?? accent,
          }}
        >
          {badge}
        </span>
      )}

      {/* Sub-label coloured by accent (reflects air quality) */}
      {sub && <p className="stat-sub" style={{ color: accent, fontWeight: 500 }}>{sub}</p>}
    </div>
  );
}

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

      <p className="stat-value" style={{ color: accent }}>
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

      {sub && <p className="stat-sub">{sub}</p>}
    </div>
  );
}

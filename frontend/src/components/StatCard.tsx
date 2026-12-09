import type { ReactNode, CSSProperties } from "react";

interface StatCardProps {
  title: string;
  value: string | number;
  sub: string;
  accent: string;
  icon?: ReactNode;
  badge?: string;       // e.g. "Good", "Moderate"
  badgeColor?: string;  // background colour for the badge
}

export default function StatCard({ title, value, sub, accent, icon, badge, badgeColor }: StatCardProps) {
  const beforeStyle: CSSProperties = { background: accent } as CSSProperties;

  return (
    <div
      className="stat-card"
      style={{ "--accent": accent } as CSSProperties}
    >
      {/* Top colour bar handled by ::before pseudo-element via CSS accent var */}
      <style>{`.stat-card { --accent: ${accent}; } .stat-card::before { background: ${accent}; }`}</style>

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
            background: badgeColor ?? accent + "22",
            color: badgeColor ? "#fff" : accent,
          }}
        >
          {badge}
        </span>
      )}

      <p className="stat-sub">{sub}</p>
    </div>
  );
}

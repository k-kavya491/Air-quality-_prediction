import type { ReactNode, CSSProperties } from "react";

interface SectionCardProps {
  id?: string;
  title: string;
  icon?: ReactNode;
  accent?: string;
  children: ReactNode;
  action?: ReactNode;
}

export default function SectionCard({ id, title, icon, accent, children, action }: SectionCardProps) {
  const topStyle: CSSProperties = accent
    ? { borderTopColor: accent, borderTopWidth: 3, borderTopStyle: "solid" }
    : {};

  return (
    <section id={id} className="card" style={topStyle}>
      <div className="card-header">
        <h2>
          {icon && <span className="card-icon">{icon}</span>}
          {title}
        </h2>
        {action && <div>{action}</div>}
      </div>
      <div>{children}</div>
    </section>
  );
}

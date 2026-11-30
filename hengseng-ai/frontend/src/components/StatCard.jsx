import React from "react";

export default function StatCard({ label, value, foot, icon: Icon, tone = "default" }) {
  const toneColor =
    tone === "bullish"
      ? "var(--bullish)"
      : tone === "bearish"
      ? "var(--bearish)"
      : tone === "neutral"
      ? "var(--neutral)"
      : "var(--text-primary)";

  return (
    <div className="card stat-card">
      <div className="stat-top">
        <span>{label}</span>
        {Icon && <Icon size={16} />}
      </div>
      <div className="stat-value" style={{ color: toneColor }}>
        {value}
      </div>
      {foot && <div className="stat-foot">{foot}</div>}
    </div>
  );
}

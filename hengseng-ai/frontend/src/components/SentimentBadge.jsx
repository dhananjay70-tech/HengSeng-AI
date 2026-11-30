import React from "react";

export default function SentimentBadge({ score, label }) {
  const resolvedLabel =
    label ||
    (score == null
      ? "Unavailable"
      : score >= 0.12
      ? "Bullish"
      : score <= -0.12
      ? "Bearish"
      : "Sideways");

  const normalized = String(resolvedLabel).toLowerCase();
  const variant =
    normalized === "bullish"
      ? "badge-bullish"
      : normalized === "bearish"
      ? "badge-bearish"
      : normalized === "sideways" || normalized === "neutral"
      ? "badge-neutral"
      : "badge-muted";

  return (
    <span className={`badge ${variant}`}>
      {resolvedLabel}
      {typeof score === "number" ? ` (${score >= 0 ? "+" : ""}${score.toFixed(2)})` : ""}
    </span>
  );
}

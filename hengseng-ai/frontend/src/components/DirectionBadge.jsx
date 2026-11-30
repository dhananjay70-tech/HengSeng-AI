import React from "react";
import { ArrowDownRight, ArrowRight, ArrowUpRight } from "lucide-react";

export default function DirectionBadge({ direction, changePct }) {
  if (!direction) {
    return <span className="badge badge-muted">No Prediction</span>;
  }

  const norm = String(direction).toLowerCase();
  const variant =
    norm === "bullish" ? "badge-bullish" : norm === "bearish" ? "badge-bearish" : "badge-neutral";

  const Icon = norm === "bullish" ? ArrowUpRight : norm === "bearish" ? ArrowDownRight : ArrowRight;

  return (
    <span className={`badge ${variant}`}>
      <Icon size={13} />
      <span>{norm}</span>
      {typeof changePct === "number" && (
        <span>
          ({changePct >= 0 ? "+" : ""}
          {changePct.toFixed(2)}%)
        </span>
      )}
    </span>
  );
}

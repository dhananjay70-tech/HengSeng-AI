import React from "react";

const MARKETS = [
  { id: "ALL", label: "All Markets" },
  { id: "HKEX", label: "Hong Kong (HKEX)" },
  { id: "KRX", label: "South Korea (KRX)" },
];

export default function MarketSelector({ value, onChange }) {
  return (
    <div className="market-selector" role="group" aria-label="Market selector">
      {MARKETS.map((m) => (
        <button
          key={m.id}
          type="button"
          className={`market-btn${value === m.id ? " active" : ""}`}
          onClick={() => onChange(m.id)}
        >
          {m.label}
        </button>
      ))}
    </div>
  );
}

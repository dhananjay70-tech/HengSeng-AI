import React, { useState } from "react";
import {
  Bar, BarChart, CartesianGrid, Cell,
  Pie, PieChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis,
} from "recharts";
import EmptyState from "./EmptyState";

const COLORS = {
  Bullish: "#10b981",
  Bearish: "#ef4444",
  Neutral: "#f59e0b",
};

const TOOLTIP_STYLE = {
  backgroundColor: "rgba(11,18,32,0.92)",
  backdropFilter: "blur(12px)",
  border: "1px solid rgba(148,163,184,0.22)",
  borderRadius: "12px",
  color: "#f1f5f9",
  fontSize: "12px",
  boxShadow: "0 10px 30px rgba(0,0,0,0.55)",
  padding: "10px 12px",
};

// Center label inside donut
function DonutLabel({ viewBox, total }) {
  const { cx, cy } = viewBox;
  return (
    <g>
      <text x={cx} y={cy - 10} textAnchor="middle" fill="#f1f5f9" fontSize={26} fontWeight={800} fontFamily="Inter">
        {total}
      </text>
      <text x={cx} y={cy + 12} textAnchor="middle" fill="#94a3b8" fontSize={11} fontFamily="Inter" letterSpacing="0.08em">
        ASSETS
      </text>
    </g>
  );
}

// Rich hover tooltip for the mentions comparison chart
function MentionsTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <div style={{ ...TOOLTIP_STYLE, minWidth: 170 }}>
      <div style={{ fontWeight: 700, marginBottom: 6 }}>{d.ticker}</div>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 14 }}>
        <span style={{ color: "#94a3b8" }}>Social Mentions</span>
        <span style={{ fontVariantNumeric: "tabular-nums" }}>{d.mentions}</span>
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 14 }}>
        <span style={{ color: "#94a3b8" }}>Sentiment Score</span>
        <span style={{ fontVariantNumeric: "tabular-nums", color: d.sentiment >= 0 ? "#34d399" : "#fb7185" }}>
          {d.sentiment >= 0 ? "+" : ""}{d.sentiment.toFixed(3)}
        </span>
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 14 }}>
        <span style={{ color: "#94a3b8" }}>n+1 Expected</span>
        <span style={{ fontVariantNumeric: "tabular-nums", color: (d.pct ?? 0) >= 0 ? "#34d399" : "#fb7185" }}>
          {d.pct == null ? "—" : `${d.pct >= 0 ? "+" : ""}${d.pct.toFixed(2)}%`}
        </span>
      </div>
    </div>
  );
}

export default function SentimentChart({ mode = "distribution", assets = [], sortKey = "mentions" }) {
  const [hidden, setHidden] = useState({});

  if (!assets || assets.length === 0) {
    return (
      <EmptyState
        title="No Sentiment Data"
        message="Sentiment metrics will appear once the backend pipeline has run."
      />
    );
  }

  /* ---- Asset Mentions Comparison (gradient bars, sortable, rich tooltip) ---- */
  if (mode === "mentions") {
    const sortedData = [...assets]
      .sort((a, b) => {
        if (sortKey === "sentiment") return (b.weighted_sentiment ?? -999) - (a.weighted_sentiment ?? -999);
        if (sortKey === "pct")       return (b.predicted_change_pct ?? -999) - (a.predicted_change_pct ?? -999);
        return (b.mentions || 0) - (a.mentions || 0);
      })
      .slice(0, 14)
      .map((a) => ({
        ticker: a.ticker,
        mentions: a.mentions || 0,
        sentiment: Number((a.weighted_sentiment ?? 0).toFixed(3)),
        pct: a.predicted_change_pct != null ? Number(a.predicted_change_pct.toFixed(2)) : null,
        direction: String(a.direction || "").toLowerCase().includes("bear")
          ? "bearish"
          : String(a.direction || "").toLowerCase().includes("bull")
          ? "bullish"
          : "neutral",
      }));

    const fillFor = (dir) =>
      dir === "bullish" ? "url(#gradBull)" : dir === "bearish" ? "url(#gradBear)" : "url(#gradNeutral)";

    return (
      <div style={{ width: "100%", height: 280 }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={sortedData} margin={{ top: 10, right: 10, left: -18, bottom: 0 }} barCategoryGap="28%">
            <defs>
              <linearGradient id="gradBull" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#34d399" stopOpacity={0.95} />
                <stop offset="100%" stopColor="#059669" stopOpacity={0.45} />
              </linearGradient>
              <linearGradient id="gradBear" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#fb7185" stopOpacity={0.95} />
                <stop offset="100%" stopColor="#e11d48" stopOpacity={0.45} />
              </linearGradient>
              <linearGradient id="gradNeutral" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#fcd34d" stopOpacity={0.95} />
                <stop offset="100%" stopColor="#d97706" stopOpacity={0.45} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke="rgba(255,255,255,0.05)" strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="ticker" tick={{ fontSize: 10, fill: "#94a3b8", fontWeight: 600 }} stroke="#1e293b" />
            <YAxis tick={{ fontSize: 10, fill: "#94a3b8" }} stroke="#1e293b" allowDecimals={false} />
            <Tooltip content={<MentionsTooltip />} cursor={{ fill: "rgba(255,255,255,0.04)" }} />
            <Bar dataKey="mentions" name="Social Mentions" radius={[7, 7, 3, 3]} maxBarSize={38}>
              {sortedData.map((entry) => (
                <Cell key={entry.ticker} fill={fillFor(entry.direction)} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    );
  }

  /* ---- Sentiment Distribution Donut (Bullish / Bearish / Neutral) ---- */
  const counts = { Bullish: 0, Bearish: 0, Neutral: 0 };
  for (const a of assets) {
    const dir = String(a.direction || "").toLowerCase();
    if (dir.includes("bull"))      counts.Bullish  += 1;
    else if (dir.includes("bear")) counts.Bearish  += 1;
    else                           counts.Neutral  += 1;
  }
  const total = assets.length;
  const pieData = Object.entries(counts)
    .map(([name, value]) => ({ name, value }))
    .filter((d) => !hidden[d.name]);

  const toggleHide = (key) => setHidden((prev) => ({ ...prev, [key]: !prev[key] }));

  return (
    <div>
      {/* Interactive legend pills */}
      <div className="legend-pills" style={{ marginBottom: 8 }}>
        {Object.entries(counts).map(([label, count]) => (
          <button
            key={label}
            className={`legend-pill lp-${label.toLowerCase()} ${hidden[label] ? "dimmed" : ""}`}
            onClick={() => toggleHide(label)}
            title="Click to toggle segment"
          >
            <span
              style={{
                width: 8, height: 8, borderRadius: "50%",
                background: COLORS[label],
                boxShadow: `0 0 6px ${COLORS[label]}`,
                display: "inline-block",
              }}
            />
            {label} · {count}
          </button>
        ))}
      </div>
      <div style={{ width: "100%", height: 240 }}>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={pieData}
              dataKey="value"
              nameKey="name"
              cx="50%" cy="50%"
              innerRadius={62} outerRadius={92}
              paddingAngle={3}
              cornerRadius={4}
              stroke="rgba(5,8,17,0.6)"
              strokeWidth={2}
              label={({ name, percent }) => `${(percent * 100).toFixed(0)}%`}
              labelLine={false}
            >
              {pieData.map((entry) => (
                <Cell key={entry.name} fill={COLORS[entry.name]} />
              ))}
              <DonutLabel total={total} />
            </Pie>
            <Tooltip
              contentStyle={TOOLTIP_STYLE}
              formatter={(val, name) => [`${val} assets (${((val / total) * 100).toFixed(1)}%)`, name]}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

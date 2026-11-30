import React from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import EmptyState from "./EmptyState";

export default function PriceChart({ prices, currency = "" }) {
  if (!prices || prices.length === 0) {
    return (
      <EmptyState
        title="No Price History"
        message="Run the pipeline or fetch market prices to inspect historical OHLCV sessions."
      />
    );
  }

  return (
    <div style={{ width: "100%", height: 300 }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={prices} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="priceFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.35} />
              <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="rgba(148, 163, 184, 0.12)" strokeDasharray="3 3" />
          <XAxis
            dataKey="session_date"
            stroke="#64748b"
            tick={{ fontSize: 11, fill: "#94a3b8" }}
            minTickGap={24}
          />
          <YAxis
            stroke="#64748b"
            tick={{ fontSize: 11, fill: "#94a3b8" }}
            domain={["auto", "auto"]}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: "#111827",
              border: "1px solid rgba(148, 163, 184, 0.25)",
              borderRadius: "8px",
              color: "#f1f5f9",
              fontSize: "12px",
            }}
            formatter={(value) => [`${Number(value).toLocaleString()} ${currency}`.trim(), "Close"]}
          />
          <Area
            type="monotone"
            dataKey="close"
            stroke="#3b82f6"
            strokeWidth={2}
            fill="url(#priceFill)"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

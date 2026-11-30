import React from "react";
import { Link } from "react-router-dom";
import SentimentBadge from "./SentimentBadge";

const fmtPrice = (v, currency) =>
  v == null
    ? "—"
    : `${Number(v).toLocaleString(undefined, { maximumFractionDigits: 2 })}${currency ? ` ${currency}` : ""}`;

function PositionBadge({ direction }) {
  const norm = String(direction || "").toLowerCase();
  const pos = norm.includes("bull") ? "LONG" : norm.includes("bear") ? "SHORT" : "HOLD";
  const cls = pos === "LONG" ? "badge-long" : pos === "SHORT" ? "badge-short" : "badge-hold";
  return <span className={`badge ${cls}`}>{pos}</span>;
}

/** Support → Resistance range bar with a cursor marking the current price. */
function SrRangeBar({ asset }) {
  const sup = asset.technical_support;
  const res = asset.technical_resistance;
  const price = asset.current_price;

  if (typeof sup !== "number" || typeof res !== "number" || res <= sup) {
    return <span style={{ color: "var(--text-muted)", fontSize: 11 }}>S/R unavailable</span>;
  }

  const pct =
    typeof price === "number"
      ? Math.min(100, Math.max(0, ((price - sup) / (res - sup)) * 100))
      : null;

  return (
    <div className="sr-bar-wrap">
      <div className="sr-bar-track">
        <div className="sr-fill" style={{ width: "100%" }} />
        {pct != null && <div className="sr-cursor" style={{ left: `${pct}%` }} />}
      </div>
      <div className="sr-labels">
        <span>{Number(sup).toLocaleString(undefined, { maximumFractionDigits: 2 })}</span>
        <span>{Number(res).toLocaleString(undefined, { maximumFractionDigits: 2 })}</span>
      </div>
    </div>
  );
}

function SourcesCell({ asset }) {
  const sources = asset.social_sources || [];
  const newsCount = asset.news_count ?? 0;
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 5, alignItems: "flex-start" }}>
      <SentimentBadge score={asset.weighted_sentiment} label={asset.direction} />
      <div className="source-chips">
        {sources.map((s) => (
          <span key={s} className="source-chip">{s}</span>
        ))}
        {newsCount > 0 && (
          <span className="source-chip" title={`${newsCount} Exa news articles`}>
            Exa News · {newsCount}
          </span>
        )}
      </div>
    </div>
  );
}

export default function TickerIntelTable({ assets, sortKey, sortOrder, onSortChange }) {
  const indicator = (key) => (sortKey === key ? (sortOrder === "asc" ? " ↑" : " ↓") : "");

  const SortableTh = ({ k, children, style }) => (
    <th className="sortable" style={style} onClick={() => onSortChange?.(k)}>
      {children}
      {indicator(k)}
    </th>
  );

  return (
    <div className="table-wrap">
      <table className="data-table">
        <thead>
          <tr>
            <th>Ticker &amp; Asset</th>
            <SortableTh k="price">Current Price</SortableTh>
            <th>Support – Resistance</th>
            <SortableTh k="sentiment">Sentiment &amp; Sources</SortableTh>
            <th style={{ textAlign: "center" }}>Position</th>
            <SortableTh k="n1" style={{ textAlign: "right" }}>n+1 Predicted</SortableTh>
          </tr>
        </thead>
        <tbody>
          {assets.map((asset) => {
            const pct = asset.predicted_change_pct;
            const pctColor =
              pct == null ? "var(--text-muted)" : pct >= 0 ? "var(--bullish)" : "var(--bearish)";
            return (
              <tr key={asset.ticker}>
                <td>
                  <Link to={`/assets/${encodeURIComponent(asset.ticker)}`} className="ticker-link">
                    {asset.ticker}
                  </Link>
                  <div style={{ fontSize: 11, color: "var(--text-secondary)", marginTop: 2, maxWidth: 220 }}>
                    {asset.name}
                  </div>
                </td>
                <td style={{ whiteSpace: "nowrap" }}>
                  {fmtPrice(asset.current_price, asset.currency)}
                  {asset.price_session_date && (
                    <div style={{ fontSize: 10, color: "var(--text-muted)" }}>{asset.price_session_date}</div>
                  )}
                </td>
                <td>
                  <SrRangeBar asset={asset} />
                </td>
                <td>
                  <SourcesCell asset={asset} />
                </td>
                <td style={{ textAlign: "center" }}>
                  <PositionBadge direction={asset.predicted_direction} />
                </td>
                <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                  <div style={{ fontWeight: 700, fontVariantNumeric: "tabular-nums" }}>
                    {fmtPrice(asset.predicted_next_close, asset.currency)}
                  </div>
                  <div style={{ fontSize: 11, fontVariantNumeric: "tabular-nums", color: pctColor }}>
                    {pct == null ? "—" : `${pct >= 0 ? "+" : ""}${Number(pct).toFixed(2)}%`}
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

import React from "react";
import { Link } from "react-router-dom";
import DirectionBadge from "./DirectionBadge";
import SentimentBadge from "./SentimentBadge";

export default function AssetTable({ assets, sortKey, sortOrder, onSortChange }) {
  const renderSortIndicator = (key) => {
    if (sortKey !== key) return "";
    return sortOrder === "asc" ? " ↑" : " ↓";
  };

  return (
    <div className="table-wrap">
      <table className="data-table">
        <thead>
          <tr>
            <th>Ticker</th>
            <th>Company</th>
            <th>Exchange</th>
            <th>Current Price</th>
            <th>
              <button
                type="button"
                className="btn"
                style={{ padding: "2px 8px", fontSize: "12px" }}
                onClick={() => onSortChange?.("mentions")}
              >
                Mentions{renderSortIndicator("mentions")}
              </button>
            </th>
            <th>
              <button
                type="button"
                className="btn"
                style={{ padding: "2px 8px", fontSize: "12px" }}
                onClick={() => onSortChange?.("weighted_sentiment")}
              >
                Sentiment{renderSortIndicator("weighted_sentiment")}
              </button>
            </th>
            <th>
              <button
                type="button"
                className="btn"
                style={{ padding: "2px 8px", fontSize: "12px" }}
                onClick={() => onSortChange?.("predicted_direction")}
              >
                Predicted Direction{renderSortIndicator("predicted_direction")}
              </button>
            </th>
            <th>Technical S / R</th>
          </tr>
        </thead>
        <tbody>
          {assets.map((asset) => (
            <tr key={asset.ticker}>
              <td>
                <Link to={`/assets/${encodeURIComponent(asset.ticker)}`} className="ticker-link">
                  {asset.ticker}
                </Link>
              </td>
              <td>{asset.name}</td>
              <td>
                <span className="badge badge-muted">{asset.exchange}</span>
              </td>
              <td>
                {asset.current_price != null
                  ? `${Number(asset.current_price).toLocaleString(undefined, {
                      maximumFractionDigits: 2,
                    })} ${asset.currency}`
                  : "—"}
              </td>
              <td>{asset.mentions ?? 0}</td>
              <td>
                <SentimentBadge score={asset.weighted_sentiment} label={asset.direction} />
              </td>
              <td>
                <DirectionBadge
                  direction={asset.predicted_direction}
                  changePct={asset.predicted_change_pct}
                />
              </td>
              <td style={{ color: "var(--text-secondary)", whiteSpace: "nowrap" }}>
                {asset.technical_support != null && asset.technical_resistance != null
                  ? `${asset.technical_support.toLocaleString()} / ${asset.technical_resistance.toLocaleString()}`
                  : "Unavailable"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

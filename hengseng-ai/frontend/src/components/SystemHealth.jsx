import React from "react";
import { Database, Globe, Newspaper, Radio, TrendingUp } from "lucide-react";

function fmtTs(ts) {
  if (!ts) return "—";
  try {
    return new Date(ts).toLocaleString(undefined, {
      month: "short",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      timeZone: "UTC",
      timeZoneName: "short",
    });
  } catch {
    return String(ts);
  }
}

function StatusDot({ ok, label }) {
  return (
    <span className={`status-dot ${ok ? "ok" : "bad"}`} title={label}>
      <span className="dot" />
      {label}
    </span>
  );
}

export default function SystemHealth({ health }) {
  const integrations = health?.integrations || {};
  const fresh = health?.data_freshness || {};
  const mongoOk = Boolean(health?.mongo_connected);

  const rows = [
    {
      icon: Radio,
      label: "Apify (Social Scraping)",
      status: integrations.apify_configured ? "Configured" : "Not configured",
      ok: Boolean(integrations.apify_configured),
      detail: `Last ingestion: ${fmtTs(fresh.last_social_ingestion_utc)}`,
    },
    {
      icon: Newspaper,
      label: "Exa (News)",
      status: integrations.exa_configured ? "Configured" : "Not configured",
      ok: Boolean(integrations.exa_configured),
      detail: `Last ingestion: ${fmtTs(fresh.last_news_ingestion_utc)}`,
    },
    {
      icon: Database,
      label: "MongoDB",
      status: mongoOk ? "Connected" : "Offline (optional)",
      ok: mongoOk,
      detail: mongoOk ? "Atlas reachable" : "Atlas unreachable — CSV artifacts used",
    },
    {
      icon: Globe,
      label: "Price Data (yfinance)",
      status: fresh.latest_price_session ? `Session ${fresh.latest_price_session}` : "No data",
      ok: Boolean(fresh.latest_price_session),
      detail: `Fetched: ${fmtTs(fresh.last_price_ingestion_utc)}`,
    },
    {
      icon: TrendingUp,
      label: "Model Predictions",
      status: fresh.latest_prediction_at_utc ? "Active" : "None",
      ok: Boolean(fresh.latest_prediction_at_utc),
      detail: `Generated: ${fmtTs(fresh.latest_prediction_at_utc)}`,
    },
  ];

  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Data Freshness &amp; System Health</h2>
          <div className="card-subtitle">
            Integration status and last successful ingestion timestamps (UTC)
          </div>
        </div>
        <StatusDot ok={Boolean(health)} label={health ? "API Live" : "API Offline"} />
      </div>
      <div className="health-grid">
        {rows.map((r) => (
          <div key={r.label} className="health-item">
            <div className="health-item-head">
              <r.icon size={15} className="health-icon" />
              <span className="health-label">{r.label}</span>
              <span className={`badge ${r.ok ? "badge-bullish" : "badge-muted"}`}>{r.status}</span>
            </div>
            <div className="health-detail">{r.detail}</div>
          </div>
        ))}
      </div>
    </section>
  );
}

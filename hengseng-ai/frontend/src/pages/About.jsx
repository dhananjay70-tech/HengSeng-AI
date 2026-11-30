import React, { useEffect, useState } from "react";
import ErrorState from "../components/ErrorState";
import LoadingState from "../components/LoadingState";
import { fetchHealth } from "../services/api";

export default function About({ snapshot, loading, error, onRefresh }) {
  const [liveHealth, setLiveHealth] = useState(null);
  const [backendLive, setBackendLive] = useState(null); // null = checking

  // Independent live ping — same source of truth as the top-bar "API Live" badge.
  useEffect(() => {
    let alive = true;
    const ping = () =>
      fetchHealth()
        .then((h) => {
          if (!alive) return;
          setLiveHealth(h);
          setBackendLive(true);
        })
        .catch(() => {
          if (!alive) return;
          setLiveHealth(null);
          setBackendLive(false);
        });
    ping();
    const id = setInterval(ping, 15000);
    return () => {
      alive = false;
      clearInterval(id);
    };
  }, []);

  if (loading && !snapshot) {
    return <LoadingState message="Checking backend status..." />;
  }

  if (error && !snapshot) {
    return <ErrorState message={error} onRetry={onRefresh} />;
  }

  const health = liveHealth || snapshot?.health || null;
  const isOnline = backendLive === true || (!backendLive && health?.status === "ok");

  return (
    <>
      <section className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">HengSeng AI — Social Sentiment Price Prediction Agent</h2>
            <div className="card-subtitle">
              Real-time market sentiment &amp; next-session price prediction for Hong Kong &amp; South Korea equities
            </div>
          </div>
          <span className={`status-pill ${isOnline ? "online" : "offline"}`}>
            {isOnline ? "● API Live" : "● Backend Offline"}
          </span>
        </div>

        <p style={{ color: "var(--text-secondary)", fontSize: 14, lineHeight: 1.6, marginTop: 0 }}>
          HengSeng AI combines social media discussion scraping (Apify for LIHKG, Telegram, and Naver Finance),
          financial news ingestion (Exa API), and historical OHLCV market data (yfinance) aligned strictly to
          exchange trading sessions to prevent look-ahead bias. FinBERT computes engagement-weighted sentiment,
          technical support/resistance is derived from OHLCV pivots, and per-asset XGBoost models forecast
          next-session closing prices with chronological walk-forward validation.
        </p>

        <div className="kv-list" style={{ marginTop: 16 }}>
          <div className="kv-item">
            <div className="kv-label">Backend Status</div>
            <div className="kv-value" style={{ color: isOnline ? "var(--bullish)" : "var(--bearish)" }}>
              {backendLive === null && !health ? "Checking…" : isOnline ? "Online — API Live" : "Offline"}
            </div>
          </div>
          <div className="kv-item">
            <div className="kv-label">Environment</div>
            <div className="kv-value">{health?.environment || "—"}</div>
          </div>
          <div className="kv-item">
            <div className="kv-label">Tracked Assets</div>
            <div className="kv-value">{health?.tracked_assets ?? snapshot?.assets?.length ?? "—"}</div>
          </div>
          <div className="kv-item">
            <div className="kv-label">Apify Integration</div>
            <div className="kv-value">
              {health?.integrations?.apify_configured ? "Configured" : "Not Configured"}
            </div>
          </div>
          <div className="kv-item">
            <div className="kv-label">Exa / Gemini</div>
            <div className="kv-value">
              {health?.integrations?.exa_configured ? "Exa ✓" : "Exa —"} /{" "}
              {health?.integrations?.gemini_configured ? "Gemini ✓" : "Gemini —"}
            </div>
          </div>
        </div>
      </section>
    </>
  );
}

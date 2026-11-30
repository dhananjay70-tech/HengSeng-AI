import React, { useEffect, useState } from "react";
import { fetchHealth, triggerPipeline } from "../services/api";
import { getSessionBadgeState } from "../services/marketStatus";

export default function TelemetryBar({ backendOnline, onRefresh, loading, market, onMarketChange, searchQuery, onSearchChange }) {
  const [time, setTime] = useState(new Date());
  const [mongoOk, setMongoOk] = useState(null);
  const [pipelineRunning, setPipelineRunning] = useState(false);
  const [pipelineErr, setPipelineErr] = useState("");

  useEffect(() => {
    const id = setInterval(() => setTime(new Date()), 1000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    if (!backendOnline) { setMongoOk(false); return; }
    fetchHealth()
      .then(d => setMongoOk(d?.mongo_connected !== false))
      .catch(() => setMongoOk(false));
  }, [backendOnline]);

  // Session badges — driven by the shared market-status helper.
  const sessions = getSessionBadgeState(time);
  const isHKEX = sessions.HKEX.open;
  const isKRX  = sessions.KRX.open;

  const utcStr = time.toUTCString().replace("GMT", "UTC").slice(0, -4);

  const handleRunPipeline = async () => {
    setPipelineRunning(true);
    setPipelineErr("");
    try {
      await triggerPipeline();
      await onRefresh?.();
    } catch (e) {
      setPipelineErr(e.message || "Pipeline failed");
    } finally {
      setPipelineRunning(false);
    }
  };

  return (
    <div className="telemetry-bar">
      {/* Session badges */}
      <span title={`${sessions.HKEX.label} local ${sessions.HKEX.localTime} · session ${sessions.HKEX.window}`}>
        <span className={`dot ${isHKEX ? "dot-green" : "dot-red"}`} />
        HKEX {isHKEX ? "Open" : "Closed"}
      </span>
      <span className="telemetry-sep">|</span>
      <span title={`${sessions.KRX.label} local ${sessions.KRX.localTime} · session ${sessions.KRX.window}`}>
        <span className={`dot ${isKRX ? "dot-green" : "dot-red"}`} />
        KRX {isKRX ? "Open" : "Closed"}
      </span>
      <span className="telemetry-sep">|</span>

      {/* 10D UTC window */}
      <span style={{ color: "#cbd5e1" }}>10D UTC Sentiment Window</span>
      <span className="telemetry-sep">|</span>

      {/* Backend / Mongo status */}
      <span>
        <span className={`dot ${backendOnline ? "dot-green" : "dot-red"}`} />
        API {backendOnline ? "Live" : "Offline"}
      </span>
      <span>
        <span className={`dot ${mongoOk ? "dot-green" : mongoOk === null ? "dot-amber" : "dot-red"}`} />
        MongoDB {mongoOk ? "Connected" : mongoOk === null ? "Checking…" : "Offline"}
      </span>
      <span className="telemetry-sep">|</span>

      {/* Clock */}
      <span style={{ fontVariantNumeric: "tabular-nums", color: "#cbd5e1" }}>{utcStr}</span>

      {/* Spacer */}
      <span style={{ flex: 1 }} />

      {/* Market filter */}
      <div className="market-selector">
        {["ALL", "HKEX", "KRX"].map(m => (
          <button key={m} className={`market-btn ${market === m ? "active" : ""}`}
            onClick={() => onMarketChange(m)}>{m === "ALL" ? "All Markets" : m}</button>
        ))}
      </div>

      {/* Search */}
      <div className="search-box">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
        </svg>
        <input
          type="search" className="input with-icon"
          placeholder="Ticker or name…"
          value={searchQuery} onChange={e => onSearchChange(e.target.value)}
          aria-label="Search assets"
        />
      </div>

      {/* Pipeline trigger — populates sentiment, predictions & evaluations */}
      <button
        type="button"
        className="btn"
        onClick={handleRunPipeline}
        disabled={pipelineRunning || loading}
        title={pipelineErr || "Run ingestion → FinBERT → XGBoost → evaluation, then refresh"}
        style={pipelineErr ? { borderColor: "rgba(239,68,68,0.5)", color: "#fca5a5" } : {}}
      >
        <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor"
          style={pipelineRunning ? { animation: "spin 0.8s linear infinite" } : {}}>
          <path d="M8 5v14l11-7z" />
        </svg>
        {pipelineRunning ? "Pipeline Running…" : "Run Pipeline"}
      </button>

      {/* Refresh */}
      <button type="button" className="btn btn-primary" onClick={onRefresh} disabled={loading || pipelineRunning}>
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"
          strokeLinecap="round" strokeLinejoin="round"
          style={loading ? { animation: "spin 0.8s linear infinite" } : {}}>
          <path d="M23 4v6h-6"/><path d="M1 20v-6h6"/>
          <path d="M3.51 9a9 9 0 0114.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0020.49 15"/>
        </svg>
        {loading ? "Refreshing…" : "Refresh"}
      </button>
    </div>
  );
}

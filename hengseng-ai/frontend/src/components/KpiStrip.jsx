import React from "react";

/**
 * Executive KPI strip shown beneath the telemetry bar.
 * All metrics are derived from the live market snapshot — nothing is fabricated.
 */
export default function KpiStrip({ snapshot }) {
  const assets = snapshot?.assets || [];
  const evaluations = snapshot?.evaluations || [];

  const sentimentValues = assets
    .map((a) => a.weighted_sentiment)
    .filter((v) => typeof v === "number" && Number.isFinite(v));
  const avgSentiment =
    sentimentValues.length > 0
      ? sentimentValues.reduce((s, v) => s + v, 0) / sentimentValues.length
      : null;

  // High-conviction = strong social sentiment OR a meaningful n+1 forecast move.
  const highConviction = assets.filter(
    (a) =>
      Math.abs(a.weighted_sentiment ?? 0) >= 0.2 ||
      Math.abs(a.predicted_change_pct ?? 0) >= 1.0
  ).length;

  // Out-of-sample n+1 hit rate = mean walk-forward directional accuracy.
  const accuracies = evaluations
    .map((e) => e.metrics?.directional_accuracy)
    .filter((v) => typeof v === "number" && Number.isFinite(v));
  const hitRate =
    accuracies.length > 0
      ? accuracies.reduce((s, v) => s + v, 0) / accuracies.length
      : null;

  const sentimentTone =
    avgSentiment == null ? "var(--text-primary)" : avgSentiment >= 0 ? "var(--bullish)" : "var(--bearish)";

  return (
    <div className="kpi-strip">
      <div className="kpi-card">
        <div className="kpi-label">Tracked Assets</div>
        <div className="kpi-value">{assets.length}</div>
        <div className="kpi-foot">HKEX &amp; KRX equity universe</div>
      </div>

      <div className="kpi-card">
        <div className="kpi-label">Avg Sentiment</div>
        <div className="kpi-value" style={{ color: sentimentTone }}>
          {avgSentiment == null
            ? "—"
            : `${avgSentiment >= 0 ? "+" : ""}${avgSentiment.toFixed(3)}`}
        </div>
        <div className="kpi-foot">Mean engagement-weighted score (10D window)</div>
      </div>

      <div className="kpi-card">
        <div className="kpi-label">High-Conviction Signals</div>
        <div className="kpi-value" style={{ color: "var(--accent-blue)" }}>
          {highConviction}
        </div>
        <div className="kpi-foot">|sentiment| ≥ 0.20 or |n+1 Δ| ≥ 1.0%</div>
      </div>

      <div className="kpi-card">
        <div className="kpi-label">OOS n+1 Hit Rate</div>
        <div className="kpi-value">
          {hitRate == null ? "—" : `${hitRate.toFixed(1)}%`}
        </div>
        <div className="kpi-foot">
          {accuracies.length > 0
            ? `Walk-forward directional accuracy · ${accuracies.length} evals`
            : "Run pipeline evaluation to populate"}
        </div>
      </div>
    </div>
  );
}

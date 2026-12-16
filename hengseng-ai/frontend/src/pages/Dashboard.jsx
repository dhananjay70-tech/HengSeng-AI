import React, { useState } from "react";
import { Link } from "react-router-dom";
import { Activity, Layers, Play, TrendingDown, TrendingUp } from "lucide-react";
import DirectionBadge from "../components/DirectionBadge";
import EmptyState from "../components/EmptyState";
import ErrorState from "../components/ErrorState";
import LoadingState from "../components/LoadingState";
import SentimentBadge from "../components/SentimentBadge";
import SentimentChart from "../components/SentimentChart";
import StatCard from "../components/StatCard";
import SystemHealth from "../components/SystemHealth";
import { triggerPipeline } from "../services/api";

export default function Dashboard({ snapshot, loading, error, onRefresh }) {
  const [runningPipeline, setRunningPipeline] = useState(false);
  const [pipelineMsg, setPipelineMsg] = useState("");
  const [pipelineErr, setPipelineErr] = useState("");
  const [mentionSort, setMentionSort] = useState("mentions");

  if (loading && !snapshot) {
    return <LoadingState message="Fetching market assets, sentiment, and predictions..." />;
  }

  if (error && !snapshot) {
    return <ErrorState message={error} onRetry={onRefresh} />;
  }

  const assets = snapshot?.assets || [];
  const predictions = snapshot?.predictions || [];

  const bullishCount = assets.filter((a) => String(a.direction).toLowerCase() === "bullish").length;
  const bearishCount = assets.filter((a) => String(a.direction).toLowerCase() === "bearish").length;
  const neutralCount = assets.length - bullishCount - bearishCount;

  const topMentioned = [...assets].sort((a, b) => (b.mentions || 0) - (a.mentions || 0)).slice(0, 5);
  const recentPredictions = [...predictions].slice(0, 6);

  const handleRunPipeline = async () => {
    setRunningPipeline(true);
    setPipelineMsg("");
    setPipelineErr("");
    try {
      const res = await triggerPipeline();
      setPipelineMsg(
        `Pipeline completed: ${res.counts?.price_rows ?? 0} price rows, ${res.counts?.predictions ?? 0} predictions.`
      );
      await onRefresh();
    } catch (err) {
      setPipelineErr(err.message || "Pipeline execution failed.");
    } finally {
      setRunningPipeline(false);
    }
  };

  return (
    <>
      {error && (
        <div className="banner-notice" style={{ borderColor: "rgba(239,68,68,0.4)", color: "#fecaca" }}>
          <span>Refresh warning: {error}</span>
          <button type="button" className="btn" onClick={onRefresh}>
            Retry
          </button>
        </div>
      )}

      <div className="banner-notice">
        <div>
          <strong>Pipeline Control:</strong> Run ingestion, FinBERT sentiment, XGBoost training &amp; next-session forecasts on the backend.
          {pipelineMsg && <span style={{ marginLeft: 10, color: "#6ee7b7" }}>{pipelineMsg}</span>}
          {pipelineErr && <span style={{ marginLeft: 10, color: "#fca5a5" }}>{pipelineErr}</span>}
        </div>
        <button
          type="button"
          className="btn btn-primary"
          onClick={handleRunPipeline}
          disabled={runningPipeline}
        >
          <Play size={14} />
          <span>{runningPipeline ? "Running Pipeline..." : "Run Pipeline"}</span>
        </button>
      </div>

      <SystemHealth health={snapshot?.health} />

      <section className="stats-grid">
        <StatCard
          label="Total Tracked Assets"
          value={assets.length}
          foot="HKEX & KRX Equities"
          icon={Layers}
        />
        <StatCard
          label="Bullish Sentiment"
          value={bullishCount}
          foot="Positive weighted sentiment"
          icon={TrendingUp}
          tone="bullish"
        />
        <StatCard
          label="Bearish Sentiment"
          value={bearishCount}
          foot="Negative weighted sentiment"
          icon={TrendingDown}
          tone="bearish"
        />
        <StatCard
          label="Neutral / Sideways"
          value={neutralCount}
          foot={`${predictions.length} active predictions`}
          icon={Activity}
          tone="neutral"
        />
      </section>

      <section className="charts-grid">
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Sentiment Distribution</h2>
              <div className="card-subtitle">Bullish vs Bearish vs Sideways across selected market</div>
            </div>
          </div>
          <SentimentChart mode="distribution" assets={assets} />
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Asset Mentions Comparison</h2>
              <div className="card-subtitle">Social volume, sentiment score &amp; n+1 expectation per ticker</div>
            </div>
            <div className="sort-strip">
              {[
                { key: "mentions", label: "Social Mentions" },
                { key: "sentiment", label: "Sentiment Score" },
                { key: "pct", label: "n+1 Expected %" },
              ].map((o) => (
                <button
                  key={o.key}
                  type="button"
                  className={`sort-btn ${mentionSort === o.key ? "active" : ""}`}
                  onClick={() => setMentionSort(o.key)}
                >
                  {o.label}
                </button>
              ))}
            </div>
          </div>
          <SentimentChart mode="mentions" assets={assets} sortKey={mentionSort} />
        </div>
      </section>

      <section className="charts-grid">
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Top Mentioned Assets</h2>
              <div className="card-subtitle">Ranked by social discussion volume</div>
            </div>
            <Link to="/markets" className="ticker-link" style={{ fontSize: 13 }}>
              View all →
            </Link>
          </div>
          {topMentioned.length === 0 ? (
            <EmptyState title="No Assets" message="No tracked assets match the current filter." />
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Ticker</th>
                    <th>Company</th>
                    <th>Mentions</th>
                    <th>Sentiment</th>
                  </tr>
                </thead>
                <tbody>
                  {topMentioned.map((asset) => (
                    <tr key={asset.ticker}>
                      <td>
                        <Link to={`/assets/${encodeURIComponent(asset.ticker)}`} className="ticker-link">
                          {asset.ticker}
                        </Link>
                      </td>
                      <td>{asset.name}</td>
                      <td>{asset.mentions ?? 0}</td>
                      <td>
                        <SentimentBadge score={asset.weighted_sentiment} label={asset.direction} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Recent Prediction Activity</h2>
              <div className="card-subtitle">Latest XGBoost next-session closing forecasts</div>
            </div>
            <Link to="/analytics" className="ticker-link" style={{ fontSize: 13 }}>
              Performance →
            </Link>
          </div>
          {recentPredictions.length === 0 ? (
            <EmptyState
              title="No Predictions Yet"
              message="Click 'Run Pipeline' above to fetch prices and generate next-session predictions."
            />
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Ticker</th>
                    <th>Last Close</th>
                    <th>Predicted Next</th>
                    <th>Direction</th>
                  </tr>
                </thead>
                <tbody>
                  {recentPredictions.map((pred) => (
                    <tr key={pred.ticker}>
                      <td>
                        <Link to={`/assets/${encodeURIComponent(pred.ticker)}`} className="ticker-link">
                          {pred.ticker}
                        </Link>
                      </td>
                      <td>
                        {Number(pred.last_close).toLocaleString(undefined, { maximumFractionDigits: 2 })}{" "}
                        {pred.currency}
                      </td>
                      <td>
                        {Number(pred.predicted_next_close).toLocaleString(undefined, {
                          maximumFractionDigits: 2,
                        })}{" "}
                        {pred.currency}
                      </td>
                      <td>
                        <DirectionBadge
                          direction={pred.predicted_direction}
                          changePct={pred.predicted_change_pct}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>
    </>
  );
}

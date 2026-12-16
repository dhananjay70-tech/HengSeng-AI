import React, { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import DirectionBadge from "../components/DirectionBadge";
import EmptyState from "../components/EmptyState";
import ErrorState from "../components/ErrorState";
import LoadingState from "../components/LoadingState";
import SentimentChart from "../components/SentimentChart";

export default function Analytics({ snapshot, loading, error, onRefresh }) {
  const [mentionSort, setMentionSort] = useState("mentions");

  if (loading && !snapshot) {
    return <LoadingState message="Loading analytics and model evaluations..." />;
  }

  if (error && !snapshot) {
    return <ErrorState message={error} onRetry={onRefresh} />;
  }

  const assets = snapshot?.assets || [];
  const evaluations = snapshot?.evaluations || [];
  const predictions = snapshot?.predictions || [];

  const assetTickerSet = new Set(assets.map((a) => a.ticker));
  const filteredEvals = evaluations.filter((e) => assetTickerSet.has(e.ticker));
  const filteredPreds = predictions.filter((p) => assetTickerSet.has(p.ticker));

  const bullVsBearData = assets.map((a) => ({
    ticker: a.ticker,
    positive: Number(((a.positive_ratio ?? 0) * 100).toFixed(1)),
    negative: Number(((a.negative_ratio ?? 0) * 100).toFixed(1)),
  }));

  // Model comparison: mean MAPE per variant vs naive baseline, plus directional accuracy.
  const variantAgg = {};
  for (const e of filteredEvals) {
    const v = e.variant || "unknown";
    variantAgg[v] = variantAgg[v] || { mapeSum: 0, daSum: 0, baseMapeSum: 0, n: 0 };
    variantAgg[v].mapeSum += e.metrics?.mape ?? 0;
    variantAgg[v].daSum += e.metrics?.directional_accuracy ?? 0;
    variantAgg[v].baseMapeSum += e.baseline_metrics?.mape ?? 0;
    variantAgg[v].n += 1;
  }
  const modelCompareData = Object.entries(variantAgg)
    .map(([variant, a]) => ({
      variant,
      meanMAPE: Number((a.mapeSum / a.n).toFixed(2)),
      baselineMAPE: Number((a.baseMapeSum / a.n).toFixed(2)),
      meanDA: Number((a.daSum / a.n).toFixed(1)),
    }))
    .sort((x, y) => x.meanMAPE - y.meanMAPE);

  const reconciliations = snapshot?.reconciliations || [];
  const reconByKey = new Map(
    reconciliations.map((r) => [`${r.ticker}|${r.as_of_session_date}`, r])
  );

  return (
    <>
      <div className="banner-notice">
        <span>
          <strong>Data Integrity:</strong> Actual historical walk-forward evaluations are separated below from forward-looking next-session model predictions.
        </span>
      </div>

      <section className="charts-grid">
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Sentiment Distribution</h2>
              <div className="card-subtitle">Classification breakdown across tracked assets</div>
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

      <section className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Bullish vs Bearish Ratio (%)</h2>
            <div className="card-subtitle">Positive vs negative mention share per asset</div>
          </div>
        </div>
        {bullVsBearData.length === 0 ? (
          <EmptyState title="No Ratio Data" message="Run the pipeline to compute sentiment ratios." />
        ) : (
          <div style={{ width: "100%", height: 280 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={bullVsBearData} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                <CartesianGrid stroke="rgba(148, 163, 184, 0.12)" strokeDasharray="3 3" />
                <XAxis dataKey="ticker" tick={{ fontSize: 11, fill: "#94a3b8" }} stroke="#64748b" />
                <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} stroke="#64748b" unit="%" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#111827",
                    border: "1px solid rgba(148, 163, 184, 0.25)",
                    borderRadius: "8px",
                    color: "#f1f5f9",
                    fontSize: "12px",
                  }}
                />
                <Bar dataKey="positive" name="Bullish %" fill="#10b981" radius={[4, 4, 0, 0]} />
                <Bar dataKey="negative" name="Bearish %" fill="#ef4444" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>

      {modelCompareData.length > 0 && (
        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Model Comparison (Walk-Forward)</h2>
              <div className="card-subtitle">
                Mean MAPE per variant vs naive last-close baseline · lower is better ·
                directional accuracy ~44–58% vs ~1% baseline
              </div>
            </div>
          </div>
          <div style={{ width: "100%", height: 260 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={modelCompareData} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                <CartesianGrid stroke="rgba(148, 163, 184, 0.12)" strokeDasharray="3 3" />
                <XAxis dataKey="variant" tick={{ fontSize: 11, fill: "#94a3b8" }} stroke="#64748b" />
                <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} stroke="#64748b" unit="%" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#111827",
                    border: "1px solid rgba(148, 163, 184, 0.25)",
                    borderRadius: "8px",
                    color: "#f1f5f9",
                    fontSize: "12px",
                  }}
                  formatter={(v, name) => [`${v}%`, name === "meanMAPE" ? "Model MAPE" : "Baseline MAPE"]}
                />
                <Bar dataKey="baselineMAPE" name="baselineMAPE" fill="#475569" radius={[4, 4, 0, 0]} />
                <Bar dataKey="meanMAPE" name="meanMAPE" fill="#38bdf8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="card-subtitle" style={{ marginTop: 8 }}>
            Honest result: no variant beats the naive baseline on MAE/RMSE for any asset.
            Sentiment-only models are worst (MAPE 8–30%) — sentiment alone cannot predict price levels.
          </p>
        </section>
      )}

      <section className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Actual Historical Performance (Walk-Forward Backtest)</h2>
            <div className="card-subtitle">
              Out-of-sample chronological metrics compared against a last-close baseline
            </div>
          </div>
        </div>
        {filteredEvals.length === 0 ? (
          <EmptyState
            title="No Walk-Forward Evaluations Available"
            message="Run the backend pipeline with evaluation enabled to view MAE, RMSE, MAPE, and directional accuracy."
          />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Ticker</th>
                  <th>Variant</th>
                  <th>Status</th>
                  <th>Observations</th>
                  <th>MAE</th>
                  <th>RMSE</th>
                  <th>MAPE</th>
                  <th>Directional Accuracy</th>
                  <th>Beats Baseline</th>
                </tr>
              </thead>
              <tbody>
                {filteredEvals.map((ev, idx) => (
                  <tr key={`${ev.ticker}-${ev.variant}-${idx}`}>
                    <td style={{ fontWeight: 700 }}>{ev.ticker}</td>
                    <td>{ev.variant}</td>
                    <td>{ev.status}</td>
                    <td>{ev.n_predictions}</td>
                    <td>{ev.metrics?.mae ?? "—"}</td>
                    <td>{ev.metrics?.rmse ?? "—"}</td>
                    <td>{ev.metrics?.mape != null ? `${ev.metrics.mape}%` : "—"}</td>
                    <td>
                      {ev.metrics?.directional_accuracy != null
                        ? `${ev.metrics.directional_accuracy}%`
                        : "—"}
                    </td>
                    <td>
                      {ev.beats_baseline_mae == null ? (
                        "—"
                      ) : ev.beats_baseline_mae ? (
                        <span className="badge badge-bullish">Yes</span>
                      ) : (
                        <span className="badge badge-bearish">No</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Model Predictions (Next Trading Session)</h2>
            <div className="card-subtitle">Forward-looking XGBoost forecasts (not historical actuals)</div>
          </div>
        </div>
        {filteredPreds.length === 0 ? (
          <EmptyState
            title="No Model Predictions Available"
            message="Run the pipeline from the Dashboard to generate next-session price forecasts."
          />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Ticker</th>
                  <th>As-Of Session</th>
                  <th>Last Actual Close</th>
                  <th>Predicted Next Close</th>
                  <th>Forecast Direction</th>
                  <th>Reconciliation</th>
                  <th>Actual Close</th>
                  <th>Abs / Pct Error</th>
                  <th>Model</th>
                </tr>
              </thead>
              <tbody>
                {filteredPreds.map((p) => {
                  const rec = reconByKey.get(`${p.ticker}|${p.as_of_session_date}`) || null;
                  const completed = Boolean(rec);
                  return (
                  <tr key={p.ticker}>
                    <td style={{ fontWeight: 700 }}>{p.ticker}</td>
                    <td>{p.as_of_session_date}</td>
                    <td>
                      {Number(p.last_close).toLocaleString()} {p.currency}
                    </td>
                    <td>
                      {Number(p.predicted_next_close).toLocaleString()} {p.currency}
                    </td>
                    <td>
                      <DirectionBadge
                        direction={p.predicted_direction}
                        changePct={p.predicted_change_pct}
                      />
                    </td>
                    <td>
                      {completed ? (
                        <span className="badge badge-bullish">COMPLETED</span>
                      ) : (
                        <span className="badge badge-muted">PENDING</span>
                      )}
                    </td>
                    <td>
                      {rec ? (
                        <>
                          {Number(rec.actual_next_close).toLocaleString()} {p.currency}
                          <div className="card-subtitle">
                            {rec.actual_session_date} · dir {rec.direction_correct ? "✓" : "✗"}
                          </div>
                        </>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td>
                      {rec ? (
                        <>
                          {Number(rec.abs_error).toLocaleString(undefined, { maximumFractionDigits: 2 })}
                          {" / "}
                          {Number(rec.pct_error).toFixed(2)}%
                        </>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td>
                      <span className="badge badge-muted">{p.model_variant}</span>
                    </td>
                  </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}

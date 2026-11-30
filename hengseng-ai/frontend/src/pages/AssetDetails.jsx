import React, { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import DirectionBadge from "../components/DirectionBadge";
import EmptyState from "../components/EmptyState";
import ErrorState from "../components/ErrorState";
import LoadingState from "../components/LoadingState";
import PriceChart from "../components/PriceChart";
import SentimentBadge from "../components/SentimentBadge";
import { fetchAssets, fetchPredictions, fetchPrices, fetchSentiment } from "../services/api";

export default function AssetDetails() {
  const { ticker } = useParams();
  const decodedTicker = decodeURIComponent(ticker || "");

  const [asset, setAsset] = useState(null);
  const [prices, setPrices] = useState([]);
  const [sentiment, setSentiment] = useState(null);
  const [prediction, setPrediction] = useState(null);
  const [evaluation, setEvaluation] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAssetDetails = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [assetsRes, pricesRes, sentRes, predRes] = await Promise.all([
        fetchAssets(),
        fetchPrices(decodedTicker, 90),
        fetchSentiment({ ticker: decodedTicker }),
        fetchPredictions(decodedTicker),
      ]);

      const foundAsset = (assetsRes?.assets || []).find((a) => a.ticker === decodedTicker) || null;
      if (!foundAsset) {
        setError(`Asset '${decodedTicker}' was not found in tracked markets.`);
        setLoading(false);
        return;
      }

      setAsset(foundAsset);
      setPrices(pricesRes?.prices || []);
      setSentiment((sentRes?.sentiment || [])[0] || null);
      setPrediction((predRes?.predictions || [])[0] || null);
      setEvaluation(predRes?.evaluations || []);
    } catch (err) {
      setError(err.message || "Failed to load asset details.");
    } finally {
      setLoading(false);
    }
  }, [decodedTicker]);

  useEffect(() => {
    loadAssetDetails();
  }, [loadAssetDetails]);

  if (loading) {
    return <LoadingState message={`Loading data for ${decodedTicker}...`} />;
  }

  if (error) {
    return <ErrorState title="Asset Details Unavailable" message={error} onRetry={loadAssetDetails} />;
  }

  const latestClose =
    prediction?.last_close ?? (prices.length > 0 ? prices[prices.length - 1].close : null);

  return (
    <>
      <div>
        <Link to="/markets" className="btn">
          <ArrowLeft size={14} />
          <span>Back to Market Analysis</span>
        </Link>
      </div>

      <section className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title" style={{ fontSize: 20 }}>
              {asset.ticker} — {asset.name}
            </h2>
            <div className="card-subtitle">
              {asset.exchange} ({asset.market}) • Timezone: {asset.timezone} • Sources:{" "}
              {asset.social_sources?.join(", ")}
            </div>
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <SentimentBadge score={sentiment?.weighted_sentiment} label={sentiment?.direction} />
            <DirectionBadge
              direction={prediction?.predicted_direction}
              changePct={prediction?.predicted_change_pct}
            />
          </div>
        </div>

        <div className="kv-list">
          <div className="kv-item">
            <div className="kv-label">Current Price</div>
            <div className="kv-value">
              {latestClose != null
                ? `${Number(latestClose).toLocaleString(undefined, { maximumFractionDigits: 2 })} ${asset.currency}`
                : "Unavailable"}
            </div>
          </div>
          <div className="kv-item">
            <div className="kv-label">Predicted Next Close</div>
            <div className="kv-value">
              {prediction?.predicted_next_close != null
                ? `${Number(prediction.predicted_next_close).toLocaleString(undefined, {
                    maximumFractionDigits: 2,
                  })} ${asset.currency}`
                : "Unavailable"}
            </div>
          </div>
          <div className="kv-item">
            <div className="kv-label">Social Mentions</div>
            <div className="kv-value">{sentiment?.mentions ?? 0}</div>
          </div>
          <div className="kv-item">
            <div className="kv-label">News Articles / Sentiment</div>
            <div className="kv-value">
              {sentiment
                ? `${sentiment.news_count ?? 0} (${Number(sentiment.news_sentiment ?? 0).toFixed(2)})`
                : "Unavailable"}
            </div>
          </div>
        </div>
      </section>

      <section className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Historical Closing Price</h2>
            <div className="card-subtitle">Actual historical OHLCV closing prices ({prices.length} sessions)</div>
          </div>
        </div>
        <PriceChart prices={prices} currency={asset.currency} />
      </section>

      <section className="charts-grid">
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Technical Support &amp; Resistance</h2>
              <div className="card-subtitle">Verified pivot &amp; rolling window indicators from OHLCV</div>
            </div>
          </div>
          {sentiment?.technical_support != null ? (
            <div className="kv-list">
              <div className="kv-item">
                <div className="kv-label">Technical Support (S1)</div>
                <div className="kv-value" style={{ color: "var(--bullish)" }}>
                  {sentiment.technical_support.toLocaleString()} {asset.currency}
                </div>
              </div>
              <div className="kv-item">
                <div className="kv-label">Pivot Point</div>
                <div className="kv-value">
                  {sentiment.pivot_point?.toLocaleString() ?? "—"} {asset.currency}
                </div>
              </div>
              <div className="kv-item">
                <div className="kv-label">Technical Resistance (R1)</div>
                <div className="kv-value" style={{ color: "var(--bearish)" }}>
                  {sentiment.technical_resistance.toLocaleString()} {asset.currency}
                </div>
              </div>
            </div>
          ) : (
            <EmptyState
              title="Technical Levels Unavailable"
              message="Run the backend pipeline to compute technical support and resistance levels."
            />
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Investor Positions, News &amp; Social Feed</h2>
              <div className="card-subtitle">Item-level backend feed status</div>
            </div>
          </div>
          <EmptyState
            title="Item-Level Endpoint Not Exposed"
            message="The FastAPI backend currently exposes aggregated sentiment counts and technical levels via /api/sentiment, without dedicated endpoints for raw social posts, individual news articles, or Gemini-extracted investor positions."
          />
        </div>
      </section>

      {evaluation.length > 0 && (
        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Walk-Forward Model Evaluation (Historical Backtest)</h2>
              <div className="card-subtitle">Out-of-sample chronological accuracy vs last-close baseline</div>
            </div>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Variant</th>
                  <th>Status</th>
                  <th>Predictions</th>
                  <th>MAE</th>
                  <th>RMSE</th>
                  <th>MAPE (%)</th>
                  <th>Directional Accuracy</th>
                </tr>
              </thead>
              <tbody>
                {evaluation.map((ev) => (
                  <tr key={ev.variant}>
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
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </>
  );
}

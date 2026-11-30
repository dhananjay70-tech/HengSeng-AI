import React, { useMemo, useState } from "react";
import EmptyState from "../components/EmptyState";
import ErrorState from "../components/ErrorState";
import LoadingState from "../components/LoadingState";
import SentimentChart from "../components/SentimentChart";
import TickerIntelTable from "../components/TickerIntelTable";

const CHART_SORTS = [
  { key: "mentions", label: "Social Mentions" },
  { key: "sentiment", label: "Sentiment Score" },
  { key: "pct", label: "n+1 Expected %" },
];

const TABLE_SORTS = [
  { key: "mentions", label: "Mentions" },
  { key: "sentiment", label: "Sentiment" },
  { key: "price", label: "Price" },
  { key: "n1", label: "n+1 Δ%" },
];

function SortPills({ options, value, onChange }) {
  return (
    <div className="sort-strip">
      <span>Sort:</span>
      {options.map((o) => (
        <button
          key={o.key}
          type="button"
          className={`sort-btn ${value === o.key ? "active" : ""}`}
          onClick={() => onChange(o.key)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

function ExchangeReport({ exchange, title, subtitle, sourceNote, assets }) {
  const [chartSort, setChartSort] = useState("mentions");
  const [tableSort, setTableSort] = useState("mentions");
  const [tableOrder, setTableOrder] = useState("desc");

  const handleTableSort = (key) => {
    if (tableSort === key) {
      setTableOrder((p) => (p === "desc" ? "asc" : "desc"));
    } else {
      setTableSort(key);
      setTableOrder("desc");
    }
  };

  const sortedAssets = useMemo(() => {
    const list = [...assets];
    const val = (a) => {
      switch (tableSort) {
        case "sentiment": return a.weighted_sentiment ?? -999;
        case "price":     return a.current_price ?? -999;
        case "n1":        return a.predicted_change_pct ?? -999;
        default:          return a.mentions ?? 0;
      }
    };
    list.sort((a, b) => {
      const d = val(b) - val(a);
      return tableOrder === "asc" ? -d : d;
    });
    return list;
  }, [assets, tableSort, tableOrder]);

  const exchangeBadge = exchange === "HKEX" ? "badge-hkex" : "badge-krx";

  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">{title}</h2>
          <div className="card-subtitle">{subtitle} · {sourceNote}</div>
        </div>
        <span className={`badge ${exchangeBadge}`}>{assets.length} assets</span>
      </div>

      <div className="charts-grid">
        <div className="subpanel">
          <div className="subpanel-title">Sentiment Distribution</div>
          <div className="subpanel-sub">Bullish / Bearish / Neutral asset split · click legend to toggle</div>
          <SentimentChart mode="distribution" assets={assets} />
        </div>

        <div className="subpanel">
          <div className="subpanel-title" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
            <span>Asset Mentions Comparison</span>
            <SortPills options={CHART_SORTS} value={chartSort} onChange={setChartSort} />
          </div>
          <div className="subpanel-sub">Top assets by selected metric · hover bars for sentiment &amp; n+1 detail</div>
          <SentimentChart mode="mentions" assets={assets} sortKey={chartSort} />
        </div>
      </div>

      <div className="subpanel" style={{ marginTop: 14 }}>
        <div className="subpanel-title" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
          <span>Sorted Ticker Intelligence</span>
          <SortPills options={TABLE_SORTS} value={tableSort} onChange={handleTableSort} />
        </div>
        <div className="subpanel-sub">Click a column header to re-sort · click ticker for full asset detail</div>
        {sortedAssets.length === 0 ? (
          <EmptyState title="No Matching Assets" message="No assets match the current search or market filter." />
        ) : (
          <TickerIntelTable
            assets={sortedAssets}
            sortKey={tableSort}
            sortOrder={tableOrder}
            onSortChange={handleTableSort}
          />
        )}
      </div>
    </section>
  );
}

export default function MarketAnalysis({ snapshot, loading, error, onRefresh, market }) {
  if (loading && !snapshot) {
    return <LoadingState message="Loading Hong Kong and South Korea market views..." />;
  }

  if (error && !snapshot) {
    return <ErrorState message={error} onRetry={onRefresh} />;
  }

  const assets = snapshot?.assets || [];
  const hkAssets = assets.filter((a) => a.exchange === "HKEX");
  const krAssets = assets.filter((a) => a.exchange === "KRX");

  return (
    <>
      <div className="banner-notice">
        <span>
          <strong>Assignment Report:</strong> Per-exchange sentiment distribution, mentions comparison, and
          sorted ticker intelligence for HKEX &amp; KRX. Source breakdown reflects configured ingestion
          pipelines; Exa chips appear when news articles are present.
        </span>
      </div>

      {assets.length === 0 ? (
        <EmptyState
          title="No Matching Assets"
          message="Try clearing your search filter or switching markets."
        />
      ) : (
        <>
          {(market === "ALL" || market === "HKEX") && (
            <ExchangeReport
              exchange="HKEX"
              title="Hong Kong Market (HKEX) — Assignment Report"
              subtitle="Social sources: LIHKG & Telegram · Positions derived from n+1 forecast direction"
              sourceNote="LIHKG / Telegram / Exa News"
              assets={hkAssets}
            />
          )}

          {(market === "ALL" || market === "KRX") && (
            <ExchangeReport
              exchange="KRX"
              title="South Korea Market (KRX) — Assignment Report"
              subtitle="Social sources: Telegram & Naver Finance · Positions derived from n+1 forecast direction"
              sourceNote="Telegram / Naver / Exa News"
              assets={krAssets}
            />
          )}
        </>
      )}
    </>
  );
}

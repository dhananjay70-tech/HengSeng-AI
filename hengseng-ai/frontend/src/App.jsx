import React, { useEffect, useState, useCallback, useMemo } from "react";
import { Routes, Route, useLocation, BrowserRouter } from "react-router-dom";
import Dashboard    from "./pages/Dashboard.jsx";
import MarketAnalysis from "./pages/MarketAnalysis.jsx";
import Analytics    from "./pages/Analytics.jsx";
import AssetDetails from "./pages/AssetDetails.jsx";
import About        from "./pages/About.jsx";
import Sidebar      from "./components/Sidebar.jsx";
import TelemetryBar from "./components/TelemetryBar.jsx";
import KpiStrip     from "./components/KpiStrip.jsx";
import ErrorBoundary from "./components/ErrorBoundary.jsx";
import { fetchMarketSnapshot } from "./services/api.js";

function AppInner() {
  const location = useLocation();

  const [snapshot, setSnapshot]       = useState(null);
  const [loading, setLoading]         = useState(false);
  const [error, setError]             = useState(null);
  const [backendOnline, setBackend]   = useState(false);
  const [market, setMarket]           = useState("ALL");
  const [searchQuery, setSearch]      = useState("");

  const loadSnapshot = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchMarketSnapshot(market);
      setSnapshot(data);
      setBackend(true);
    } catch (e) {
      setError(e.message);
      setBackend(false);
    } finally {
      setLoading(false);
    }
  }, [market]);

  useEffect(() => { loadSnapshot(); }, [loadSnapshot]);

  const handleRefresh = useCallback(() => loadSnapshot(), [loadSnapshot]);

  // Quick-search: filter the asset universe (and dependent predictions) by ticker/name.
  const filteredSnapshot = useMemo(() => {
    if (!snapshot) return snapshot;
    const q = searchQuery.trim().toLowerCase();
    if (!q) return snapshot;
    const assets = (snapshot.assets || []).filter(
      (a) =>
        String(a.ticker || "").toLowerCase().includes(q) ||
        String(a.name || "").toLowerCase().includes(q)
    );
    const tickers = new Set(assets.map((a) => a.ticker));
    return {
      ...snapshot,
      assets,
      predictions: (snapshot.predictions || []).filter((p) => tickers.has(p.ticker)),
    };
  }, [snapshot, searchQuery]);

  const sharedProps = { snapshot: filteredSnapshot, loading, error, onRefresh: handleRefresh, searchQuery };

  return (
    <div className="app-container">
      <Sidebar backendOnline={backendOnline} />
      <div className="main-content">
        {/* Top telemetry / status bar replaces the old blank top-left void */}
        <TelemetryBar
          backendOnline={backendOnline}
          onRefresh={handleRefresh}
          loading={loading}
          market={market}
          onMarketChange={setMarket}
          searchQuery={searchQuery}
          onSearchChange={setSearch}
        />

        {/* Executive KPI strip — computed live from the snapshot */}
        <KpiStrip snapshot={snapshot} />

        <ErrorBoundary>
          <div className="page-content">
            <Routes>
              <Route path="/"         element={<Dashboard    {...sharedProps} />} />
              <Route path="/markets"  element={<MarketAnalysis {...sharedProps} market={market} />} />
              <Route path="/analytics" element={<Analytics   {...sharedProps} />} />
              <Route path="/assets/:ticker" element={<AssetDetails {...sharedProps} />} />
              <Route path="/about"    element={<About />} />
            </Routes>
          </div>
        </ErrorBoundary>
      </div>
    </div>
  );
}

export default function App() {
  return <AppInner />;
}

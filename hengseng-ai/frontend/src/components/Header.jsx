import React from "react";
import { RefreshCw, Search } from "lucide-react";
import MarketSelector from "./MarketSelector";

export default function Header({
  title,
  subtitle,
  market,
  onMarketChange,
  searchQuery,
  onSearchChange,
  onRefresh,
  loading,
}) {
  return (
    <header className="topbar">
      <div className="topbar-left">
        <h1 className="topbar-title">{title}</h1>
        {subtitle && <div className="topbar-subtitle">{subtitle}</div>}
      </div>

      <div className="topbar-controls">
        <MarketSelector value={market} onChange={onMarketChange} />

        <div className="search-box">
          <Search size={15} />
          <input
            type="search"
            className="input with-icon"
            placeholder="Search ticker or name..."
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            aria-label="Search assets"
          />
        </div>

        <button type="button" className="btn" onClick={onRefresh} disabled={loading}>
          <RefreshCw size={14} className={loading ? "spin-icon" : ""} />
          <span>{loading ? "Refreshing..." : "Refresh"}</span>
        </button>
      </div>
    </header>
  );
}

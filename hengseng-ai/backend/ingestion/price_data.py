"""Phase 3: Historical stock price ingestion via yfinance with exchange timezone handling."""

from __future__ import annotations

import logging
import time
from datetime import datetime, time as dt_time, timezone
from typing import Dict, List, Optional
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf

from config.assets import ASSETS, AssetConfig, get_asset
from config.settings import RAW_DATA_DIR

logger = logging.getLogger(__name__)


def _compute_session_close_utc(session_date: pd.Timestamp, asset: AssetConfig) -> datetime:
    """Compute exact UTC close timestamp for a local exchange trading session date."""
    try:
        hour, minute = (int(part) for part in asset.market_close_local.split(":"))
    except (ValueError, AttributeError) as exc:
        raise ValueError(
            f"Invalid market_close_local '{asset.market_close_local}' for {asset.ticker}"
        ) from exc
    tz = ZoneInfo(asset.timezone)
    local_close = datetime.combine(session_date.date(), dt_time(hour=hour, minute=minute), tzinfo=tz)
    return local_close.astimezone(timezone.utc)


def fetch_asset_prices(
    asset: AssetConfig,
    period: str = "6mo",
    interval: str = "1d",
    max_retries: int = 3,
) -> pd.DataFrame:
    """Fetch historical OHLCV data for a single asset and normalize session metadata."""
    last_exc: Optional[Exception] = None
    for attempt in range(1, max_retries + 1):
        try:
            ticker_obj = yf.Ticker(asset.ticker)
            hist = ticker_obj.history(period=period, interval=interval, auto_adjust=False)
            if hist is None or hist.empty:
                logger.warning("yfinance returned empty history for %s.", asset.ticker)
                return pd.DataFrame()

            df = hist.copy()
            idx = pd.to_datetime(df.index)
            tz = ZoneInfo(asset.timezone)
            if idx.tz is None:
                idx = idx.tz_localize(tz)
            else:
                idx = idx.tz_convert(tz)

            df.index = idx
            df = df.reset_index()
            # yfinance names the date column "Date" (or "Datetime"/"index" variants).
            date_col = next(
                (c for c in df.columns if str(c).lower() in ("date", "datetime", "timestamp", "index")),
                df.columns[0],
            )
            df = df.rename(columns={date_col: "timestamp_local"})

            df["session_date"] = pd.to_datetime(df["timestamp_local"]).dt.strftime("%Y-%m-%d")
            df["market_close_utc"] = [
                _compute_session_close_utc(pd.Timestamp(ts), asset).isoformat()
                for ts in df["timestamp_local"]
            ]
            df["ticker"] = asset.ticker
            df["exchange"] = asset.exchange
            df["currency"] = asset.currency

            expected_cols = [
                "ticker",
                "exchange",
                "currency",
                "session_date",
                "market_close_utc",
                "Open",
                "High",
                "Low",
                "Close",
                "Volume",
            ]
            available_cols = [col for col in expected_cols if col in df.columns]
            df = df[available_cols].rename(
                columns={
                    "Open": "open",
                    "High": "high",
                    "Low": "low",
                    "Close": "close",
                    "Volume": "volume",
                }
            )
            if "close" not in df.columns:
                logger.error("yfinance output for %s missing 'Close' column; skipping.", asset.ticker)
                return pd.DataFrame()
            df = df.dropna(subset=["close"]).drop_duplicates(subset=["ticker", "session_date"])
            df = df.sort_values("session_date").reset_index(drop=True)
            return df
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            backoff = 2 ** attempt
            logger.warning(
                "yfinance fetch failed for %s (attempt %d/%d): %s. Retrying in %ds.",
                asset.ticker,
                attempt,
                max_retries,
                exc,
                backoff,
            )
            time.sleep(backoff)

    logger.error("Failed to fetch yfinance prices for %s: %s", asset.ticker, last_exc)
    return pd.DataFrame()


def fetch_all_prices(
    period: str = "6mo",
    tickers: Optional[List[str]] = None,
    save_raw: bool = True,
) -> pd.DataFrame:
    """Fetch historical OHLCV prices for all tracked assets (or a subset)."""
    selected_assets: List[AssetConfig] = []
    if tickers:
        for t in tickers:
            asset = get_asset(t)
            if asset:
                selected_assets.append(asset)
    else:
        selected_assets = list(ASSETS)

    frames: List[pd.DataFrame] = []
    for asset in selected_assets:
        df = fetch_asset_prices(asset=asset, period=period)
        if not df.empty:
            frames.append(df)

    if not frames:
        return pd.DataFrame()

    combined = pd.concat(frames, ignore_index=True)
    if save_raw:
        out_path = RAW_DATA_DIR / "prices_raw.csv"
        combined.to_csv(out_path, index=False)
        logger.info("Saved raw price history (%d rows) to %s", len(combined), out_path)

    return combined

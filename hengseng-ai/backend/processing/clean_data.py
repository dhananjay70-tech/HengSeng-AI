"""Phase 4a: Data cleaning and normalization for social posts, news, and prices."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List

import pandas as pd

from config.settings import PROCESSED_DATA_DIR
from processing.ticker_mapping import identify_tickers

logger = logging.getLogger(__name__)

_WHITESPACE_RE = re.compile(r"\s+")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(text: str) -> str:
    """Strip control characters and collapse excessive whitespace."""
    if not isinstance(text, str):
        return ""
    cleaned = _CONTROL_CHARS_RE.sub(" ", text)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def _to_utc_iso(value: Any) -> str | None:
    if value is None or value == "":
        return None
    try:
        dt = pd.to_datetime(value, utc=True)
        if pd.isna(dt):
            return None
        return dt.to_pydatetime().astimezone(timezone.utc).isoformat()
    except Exception:  # noqa: BLE001
        return None


def clean_social_posts(posts: List[Dict[str, Any]], save_processed: bool = True) -> pd.DataFrame:
    """Clean, deduplicate, and explode/normalize social posts into a DataFrame."""
    columns = [
        "post_id",
        "source",
        "market",
        "ticker",
        "text",
        "timestamp_utc",
        "likes",
        "reposts",
        "views",
        "author_followers",
        "author",
        "url",
    ]
    if not posts:
        return pd.DataFrame(columns=columns)

    rows: List[Dict[str, Any]] = []
    for post in posts:
        text = clean_text(str(post.get("text", "")))
        ts_utc = _to_utc_iso(post.get("timestamp_utc") or post.get("timestamp"))
        if not text or not ts_utc:
            continue

        tickers = post.get("tickers") or identify_tickers(text)
        if isinstance(tickers, str):
            tickers = [t.strip() for t in tickers.split(",") if t.strip()]
        if not tickers:
            continue

        for ticker in tickers:
            rows.append(
                {
                    "post_id": str(post.get("post_id", "")),
                    "source": str(post.get("source", "unknown")),
                    "market": str(post.get("market", "")),
                    "ticker": str(ticker),
                    "text": text,
                    "timestamp_utc": ts_utc,
                    "likes": max(0, int(post.get("likes", 0) or 0)),
                    "reposts": max(0, int(post.get("reposts", 0) or 0)),
                    "views": max(0, int(post.get("views", 0) or 0)),
                    "author_followers": max(0, int(post.get("author_followers", 0) or 0)),
                    "author": str(post.get("author", "") or ""),
                    "url": str(post.get("url", "") or ""),
                }
            )

    if not rows:
        return pd.DataFrame(columns=columns)

    df = pd.DataFrame(rows)
    df = df.drop_duplicates(subset=["post_id", "ticker"]).drop_duplicates(subset=["source", "ticker", "text"])
    df = df.sort_values("timestamp_utc").reset_index(drop=True)

    if save_processed:
        out_path = PROCESSED_DATA_DIR / "social_cleaned.csv"
        df.to_csv(out_path, index=False)
        logger.info("Saved cleaned social posts (%d rows) to %s", len(df), out_path)

    return df


def clean_news_articles(articles: List[Dict[str, Any]], save_processed: bool = True) -> pd.DataFrame:
    """Clean and deduplicate financial news articles."""
    columns = [
        "article_id",
        "ticker",
        "asset_name",
        "exchange",
        "headline",
        "highlights",
        "text_for_sentiment",
        "url",
        "published_at_utc",
    ]
    if not articles:
        return pd.DataFrame(columns=columns)

    rows: List[Dict[str, Any]] = []
    for art in articles:
        headline = clean_text(str(art.get("headline", "")))
        highlights = clean_text(str(art.get("highlights", "")))
        pub_utc = _to_utc_iso(art.get("published_at_utc") or art.get("published_at"))
        ticker = str(art.get("ticker", "")).strip()
        if not ticker or not pub_utc or (not headline and not highlights):
            continue

        combined = f"{headline}. {highlights}".strip(". ")
        rows.append(
            {
                "article_id": str(art.get("article_id", "")),
                "ticker": ticker,
                "asset_name": str(art.get("asset_name", "")),
                "exchange": str(art.get("exchange", "")),
                "headline": headline,
                "highlights": highlights,
                "text_for_sentiment": combined,
                "url": str(art.get("url", "") or ""),
                "published_at_utc": pub_utc,
            }
        )

    if not rows:
        return pd.DataFrame(columns=columns)

    df = pd.DataFrame(rows)
    df = df.drop_duplicates(subset=["ticker", "url"]).drop_duplicates(subset=["ticker", "headline"])
    df = df.sort_values("published_at_utc").reset_index(drop=True)

    if save_processed:
        out_path = PROCESSED_DATA_DIR / "news_cleaned.csv"
        df.to_csv(out_path, index=False)
        logger.info("Saved cleaned news articles (%d rows) to %s", len(df), out_path)

    return df


def clean_price_data(prices_df: pd.DataFrame, save_processed: bool = True) -> pd.DataFrame:
    """Validate and clean historical OHLCV price data."""
    if prices_df is None or prices_df.empty:
        return pd.DataFrame()

    df = prices_df.copy()
    df = df.dropna(subset=["ticker", "session_date", "close"])
    for col in ("open", "high", "low", "close", "volume"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["close"])
    df = df[df["close"] > 0]
    df = df.drop_duplicates(subset=["ticker", "session_date"])
    df = df.sort_values(["ticker", "session_date"]).reset_index(drop=True)

    if save_processed:
        out_path = PROCESSED_DATA_DIR / "prices_cleaned.csv"
        df.to_csv(out_path, index=False)
        logger.info("Saved cleaned prices (%d rows) to %s", len(df), out_path)

    return df

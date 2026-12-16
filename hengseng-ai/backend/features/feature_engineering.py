"""Phase 7: Leak-free feature engineering combining technical indicators and sentiment."""

from __future__ import annotations

import logging
from typing import List, Optional

import numpy as np
import pandas as pd

from config.settings import PROCESSED_DATA_DIR
from intelligence.sentiment import aggregate_weighted_sentiment

logger = logging.getLogger(__name__)

PRICE_FEATURES: List[str] = [
    "close",
    "return_1d",
    "return_3d",
    "return_5d",
    "volume_change_1d",
    "volatility_5d",
    "volatility_10d",
    "rsi_14",
    "sma_5_ratio",
    "sma_20_ratio",
    "ema_20_ratio",
    "macd",
    "macd_signal",
    "macd_hist",
    "hl_spread",
]

SENTIMENT_FEATURES: List[str] = [
    "social_sentiment_score",
    "news_sentiment_score",
    "social_mentions",
    "news_count",
    "positive_ratio",
    "negative_ratio",
    "engagement_score",
    "sentiment_change",
]

COMBINED_FEATURES: List[str] = PRICE_FEATURES + SENTIMENT_FEATURES


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Compute Wilder-style RSI without look-ahead bias."""
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi.fillna(50.0)


def _aggregate_social_by_session(social_df: Optional[pd.DataFrame]) -> pd.DataFrame:
    cols = [
        "ticker",
        "session_date",
        "social_sentiment_score",
        "social_mentions",
        "positive_ratio",
        "negative_ratio",
        "engagement_score",
    ]
    if social_df is None or social_df.empty:
        return pd.DataFrame(columns=cols)

    rows = []
    for (ticker, session_date), group in social_df.groupby(["ticker", "session_date"]):
        agg = aggregate_weighted_sentiment(group)
        rows.append(
            {
                "ticker": ticker,
                "session_date": session_date,
                "social_sentiment_score": agg["weighted_sentiment"],
                "social_mentions": agg["mentions"],
                "positive_ratio": agg["positive_ratio"],
                "negative_ratio": agg["negative_ratio"],
                "engagement_score": agg["total_engagement"],
            }
        )
    return pd.DataFrame(rows, columns=cols)


def _aggregate_news_by_session(news_df: Optional[pd.DataFrame]) -> pd.DataFrame:
    cols = ["ticker", "session_date", "news_sentiment_score", "news_count"]
    if news_df is None or news_df.empty:
        return pd.DataFrame(columns=cols)

    rows = []
    for (ticker, session_date), group in news_df.groupby(["ticker", "session_date"]):
        score = float(group["sentiment_score"].mean()) if "sentiment_score" in group.columns else 0.0
        rows.append(
            {
                "ticker": ticker,
                "session_date": session_date,
                "news_sentiment_score": score,
                "news_count": len(group),
            }
        )
    return pd.DataFrame(rows, columns=cols)


def build_feature_matrix(
    prices_df: pd.DataFrame,
    social_df: Optional[pd.DataFrame] = None,
    news_df: Optional[pd.DataFrame] = None,
    save_processed: bool = True,
) -> pd.DataFrame:
    """
    Construct chronological feature matrix per ticker and trading session.

    `target_next_close` is the next trading session's closing price (shifted -1).
    The final session per ticker has `target_next_close = NaN` and is used for live prediction.
    """
    if prices_df is None or prices_df.empty:
        return pd.DataFrame()

    social_agg = _aggregate_social_by_session(social_df)
    news_agg = _aggregate_news_by_session(news_df)

    asset_frames: List[pd.DataFrame] = []
    for ticker, group in prices_df.groupby("ticker"):
        df = group.sort_values("session_date").reset_index(drop=True).copy()
        close = df["close"].astype(float)
        high = df["high"].astype(float) if "high" in df.columns else close
        low = df["low"].astype(float) if "low" in df.columns else close
        volume = df["volume"].astype(float) if "volume" in df.columns else pd.Series(0.0, index=df.index)

        df["return_1d"] = close.pct_change(1).fillna(0.0)
        df["return_3d"] = close.pct_change(3).fillna(0.0)
        df["return_5d"] = close.pct_change(5).fillna(0.0)
        df["volume_change_1d"] = volume.pct_change(1).replace([np.inf, -np.inf], 0.0).fillna(0.0)
        df["volatility_5d"] = df["return_1d"].rolling(5, min_periods=2).std().fillna(0.0)
        df["volatility_10d"] = df["return_1d"].rolling(10, min_periods=2).std().fillna(0.0)
        df["rsi_14"] = compute_rsi(close, period=14)

        sma5 = close.rolling(5, min_periods=1).mean()
        sma20 = close.rolling(20, min_periods=1).mean()
        ema20 = close.ewm(span=20, adjust=False).mean()
        ema12 = close.ewm(span=12, adjust=False).mean()
        ema26 = close.ewm(span=26, adjust=False).mean()
        macd = ema12 - ema26
        macd_signal = macd.ewm(span=9, adjust=False).mean()
        df["sma_5_ratio"] = (close / sma5 - 1.0).fillna(0.0)
        df["sma_20_ratio"] = (close / sma20 - 1.0).fillna(0.0)
        df["ema_20_ratio"] = (close / ema20 - 1.0).fillna(0.0)
        df["macd"] = macd.fillna(0.0)
        df["macd_signal"] = macd_signal.fillna(0.0)
        df["macd_hist"] = (macd - macd_signal).fillna(0.0)
        df["hl_spread"] = ((high - low) / close.replace(0.0, np.nan)).fillna(0.0)

        df = df.merge(social_agg[social_agg["ticker"] == ticker], on=["ticker", "session_date"], how="left")
        df = df.merge(news_agg[news_agg["ticker"] == ticker], on=["ticker", "session_date"], how="left")

        for col in (
            "social_sentiment_score",
            "news_sentiment_score",
            "social_mentions",
            "news_count",
            "positive_ratio",
            "negative_ratio",
            "engagement_score",
        ):
            df[col] = df[col].fillna(0.0)

        # n+1 fix: social/news published AFTER the last market close are bucketed as
        # "NEXT_SESSION" by time alignment. They never match a price session_date, so
        # the merge above drops them — but they are exactly the freshest signals for
        # the upcoming session. Recompute the prediction row's sentiment features over
        # {last_session, NEXT_SESSION} so post-close chatter feeds the n+1 forecast.
        last_idx = len(df) - 1
        if last_idx >= 0:
            last_session = str(df.loc[last_idx, "session_date"])
            event_sessions = {last_session, "NEXT_SESSION"}

            if (
                social_df is not None
                and not social_df.empty
                and "sentiment_score" in social_df.columns
                and "session_date" in social_df.columns
            ):
                sub_social = social_df[
                    (social_df["ticker"] == ticker)
                    & (social_df["session_date"].astype(str).isin(event_sessions))
                ]
                if not sub_social.empty:
                    pred_agg = aggregate_weighted_sentiment(sub_social)
                    df.loc[last_idx, "social_sentiment_score"] = pred_agg["weighted_sentiment"]
                    df.loc[last_idx, "social_mentions"] = pred_agg["mentions"]
                    df.loc[last_idx, "positive_ratio"] = pred_agg["positive_ratio"]
                    df.loc[last_idx, "negative_ratio"] = pred_agg["negative_ratio"]
                    df.loc[last_idx, "engagement_score"] = pred_agg["total_engagement"]

            if news_df is not None and not news_df.empty and "session_date" in news_df.columns:
                sub_news = news_df[
                    (news_df["ticker"] == ticker)
                    & (news_df["session_date"].astype(str).isin(event_sessions))
                ]
                if not sub_news.empty:
                    df.loc[last_idx, "news_count"] = len(sub_news)
                    if "sentiment_score" in sub_news.columns:
                        mean_sent = pd.to_numeric(sub_news["sentiment_score"], errors="coerce").mean()
                        df.loc[last_idx, "news_sentiment_score"] = (
                            0.0 if pd.isna(mean_sent) else float(mean_sent)
                        )

        df["sentiment_change"] = df["social_sentiment_score"].diff().fillna(0.0)
        df["target_next_close"] = close.shift(-1)
        asset_frames.append(df)

    full_df = pd.concat(asset_frames, ignore_index=True)
    full_df = full_df.sort_values(["ticker", "session_date"]).reset_index(drop=True)

    if save_processed:
        out_path = PROCESSED_DATA_DIR / "features_matrix.csv"
        full_df.to_csv(out_path, index=False)
        logger.info("Saved feature matrix (%d rows) to %s", len(full_df), out_path)

    return full_df

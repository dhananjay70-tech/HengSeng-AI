"""Phase 4b: Trading-session alignment for social and news records without look-ahead bias."""

from __future__ import annotations

import bisect
import logging
from typing import Dict, List, Tuple

import pandas as pd

from config.settings import PROCESSED_DATA_DIR

logger = logging.getLogger(__name__)


def _build_session_schedule(prices_df: pd.DataFrame) -> Dict[str, Tuple[List[pd.Timestamp], List[str]]]:
    """Build sorted UTC close timestamps and session_date labels per ticker."""
    schedule: Dict[str, Tuple[List[pd.Timestamp], List[str]]] = {}
    if prices_df is None or prices_df.empty:
        return schedule

    for ticker, group in prices_df.groupby("ticker"):
        ordered = group.sort_values("session_date")
        closes = [pd.Timestamp(ts).tz_convert("UTC") if pd.Timestamp(ts).tzinfo else pd.Timestamp(ts, tz="UTC") for ts in ordered["market_close_utc"]]
        dates = [str(d) for d in ordered["session_date"]]
        schedule[str(ticker)] = (closes, dates)
    return schedule


def assign_trading_session(
    timestamp_utc: pd.Timestamp,
    close_times_utc: List[pd.Timestamp],
    session_dates: List[str],
) -> str:
    """
    Assign a UTC event timestamp to the trading session it belongs to.

    Rule (leak-free):
    - The first close_time strictly greater than the event timestamp determines the
      session the event belongs to (bisect_left over sorted close times).
    - Events at/after the latest known close_time belong to 'NEXT_SESSION'
      so they feed the live next-session prediction without leaking into history.
    """
    if not close_times_utc:
        return "NEXT_SESSION"

    idx = bisect.bisect_left(close_times_utc, timestamp_utc)
    if idx >= len(session_dates):
        return "NEXT_SESSION"
    return session_dates[idx]


def align_records_to_sessions(
    records_df: pd.DataFrame,
    prices_df: pd.DataFrame,
    timestamp_col: str,
    output_filename: str | None = None,
) -> pd.DataFrame:
    """Align social posts or news DataFrame to exchange trading sessions."""
    if records_df is None or records_df.empty:
        return records_df.copy() if records_df is not None else pd.DataFrame()

    schedule = _build_session_schedule(prices_df)
    df = records_df.copy()

    aligned_sessions: List[str] = []
    for _, row in df.iterrows():
        ticker = str(row["ticker"])
        ts = pd.Timestamp(row[timestamp_col])
        ts_utc = ts.tz_convert("UTC") if ts.tzinfo else ts.tz_localize("UTC")

        if ticker in schedule:
            closes, dates = schedule[ticker]
            aligned_sessions.append(assign_trading_session(ts_utc, closes, dates))
        else:
            # Ticker has no price schedule — cannot map to a real session.
            aligned_sessions.append("NEXT_SESSION")

    df["session_date"] = aligned_sessions

    if output_filename:
        out_path = PROCESSED_DATA_DIR / output_filename
        df.to_csv(out_path, index=False)
        logger.info("Saved session-aligned records (%d rows) to %s", len(df), out_path)

    return df

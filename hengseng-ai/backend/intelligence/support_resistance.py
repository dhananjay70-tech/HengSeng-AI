"""Phase 6b: Verified technical support and resistance calculation from OHLCV prices."""

from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd


def calculate_technical_support_resistance(
    prices_df: pd.DataFrame,
    lookback: int = 20,
) -> Dict[str, float | List[float] | None]:
    """
    Calculate verified technical support & resistance levels from OHLCV history.

    Strictly separate from investor-mentioned support/resistance opinions.
    Uses rolling window highs/lows and classic floor pivot levels from the latest session.
    """
    if prices_df is None or prices_df.empty:
        return {
            "technical_support": None,
            "technical_resistance": None,
            "pivot_point": None,
            "support_levels": [],
            "resistance_levels": [],
        }

    ordered = prices_df.sort_values("session_date").tail(max(lookback, 1))
    latest = ordered.iloc[-1]

    high = float(latest["high"]) if "high" in ordered.columns and pd.notna(latest["high"]) else float(latest["close"])
    low = float(latest["low"]) if "low" in ordered.columns and pd.notna(latest["low"]) else float(latest["close"])
    close = float(latest["close"])

    pivot = (high + low + close) / 3.0
    r1 = 2.0 * pivot - low
    s1 = 2.0 * pivot - high
    r2 = pivot + (high - low)
    s2 = pivot - (high - low)

    window_low = float(ordered["low"].min()) if "low" in ordered.columns else float(ordered["close"].min())
    window_high = float(ordered["high"].max()) if "high" in ordered.columns else float(ordered["close"].max())

    supports = sorted({round(val, 4) for val in (s2, s1, window_low) if np.isfinite(val)})
    resistances = sorted({round(val, 4) for val in (r1, r2, window_high) if np.isfinite(val)})

    return {
        "technical_support": round(s1, 4),
        "technical_resistance": round(r1, 4),
        "pivot_point": round(pivot, 4),
        "support_levels": supports,
        "resistance_levels": resistances,
    }

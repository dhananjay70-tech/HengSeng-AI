"""Phase 5b: Market direction classification (bullish, bearish, sideways)."""

from __future__ import annotations

from typing import Literal

DirectionLabel = Literal["bullish", "bearish", "sideways"]


def classify_direction(
    weighted_sentiment: float,
    positive_ratio: float = 0.0,
    negative_ratio: float = 0.0,
    bullish_threshold: float = 0.12,
    bearish_threshold: float = -0.12,
) -> DirectionLabel:
    """
    Classify market sentiment direction into 'bullish', 'bearish', or 'sideways'.

    Combines engagement-weighted sentiment score with directional mention dominance.
    """
    if weighted_sentiment >= bullish_threshold and positive_ratio >= negative_ratio:
        return "bullish"
    if weighted_sentiment <= bearish_threshold and negative_ratio >= positive_ratio:
        return "bearish"
    return "sideways"

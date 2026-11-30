"""Unit tests for ticker mapping, ingestion normalization, sentiment scoring, and direction."""

from __future__ import annotations

import pandas as pd

from ingestion.apify_scraper import deduplicate_posts, normalize_apify_item
from intelligence.direction import classify_direction
from intelligence.sentiment import aggregate_weighted_sentiment, compute_engagement_weight
from processing.ticker_mapping import identify_tickers, map_alias_to_asset


def test_identify_tickers_hk_and_kr_aliases() -> None:
    assert "0700.HK" in identify_tickers("Tencent (0700.HK) cloud growth looks strong")
    assert "9988.HK" in identify_tickers("阿里巴巴 9988 rebound expected")
    assert "005930.KS" in identify_tickers("삼성전자 HBM demand rising")
    assert "035420.KS" in identify_tickers("Naver AI search update")
    assert identify_tickers("No relevant stock mentioned here") == []


def test_map_alias_to_asset() -> None:
    asset = map_alias_to_asset("SK Hynix")
    assert asset is not None
    assert asset.ticker == "000660.KS"
    assert asset.exchange == "KRX"


def test_normalize_and_deduplicate_apify_item() -> None:
    raw = {
        "id": "msg-1",
        "text": "Tencent 0700.HK earnings beat!",
        "createdAt": "2026-11-28T05:00:00Z",
        "likes": 12,
        "reposts": 3,
        "views": 400,
        "authorFollowers": 1500,
    }
    norm = normalize_apify_item(raw, source="LIHKG", market="Hong Kong")
    assert norm is not None
    assert norm["timestamp_utc"].endswith("+00:00")
    assert "0700.HK" in norm["tickers"]
    assert norm["likes"] == 12

    deduped = deduplicate_posts([norm, dict(norm)])
    assert len(deduped) == 1


def test_engagement_weight_and_aggregate_sentiment() -> None:
    w_low = compute_engagement_weight(likes=0, reposts=0, views=0, author_followers=0)
    w_high = compute_engagement_weight(likes=50, reposts=10, views=2000, author_followers=5000)
    assert w_high > w_low >= 1.0

    df = pd.DataFrame(
        [
            {"positive": 0.9, "negative": 0.05, "neutral": 0.05, "sentiment_score": 0.85, "engagement_weight": 10.0},
            {"positive": 0.1, "negative": 0.8, "neutral": 0.1, "sentiment_score": -0.70, "engagement_weight": 1.0},
        ]
    )
    agg = aggregate_weighted_sentiment(df)
    assert agg["mentions"] == 2
    assert agg["weighted_sentiment"] > 0.5
    assert classify_direction(agg["weighted_sentiment"], agg["positive_ratio"], agg["negative_ratio"]) == "bullish"
    assert classify_direction(-0.4, 0.2, 0.8) == "bearish"
    assert classify_direction(0.02, 0.5, 0.5) == "sideways"

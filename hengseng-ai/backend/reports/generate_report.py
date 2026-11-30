"""Requirement 10: Exchange-wise report generation with rankings, charts, and model performance."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from config.assets import ASSETS
from config.settings import REPORTS_OUTPUT_DIR
from intelligence.direction import classify_direction

logger = logging.getLogger(__name__)


def _generate_exchange_chart(exchange: str, ranked_rows: List[Dict[str, Any]]) -> Optional[str]:
    """Generate a horizontal bar chart of weighted sentiment and predicted return per exchange."""
    if not ranked_rows:
        return None

    tickers = [r["ticker"] for r in ranked_rows]
    sentiments = [float(r["weighted_sentiment"]) for r in ranked_rows]
    pred_changes = [float(r["predicted_change_pct"]) for r in ranked_rows]

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    fig.suptitle(f"HengSeng AI — {exchange} Market Intelligence", fontsize=12, fontweight="bold")

    axes[0].barh(tickers, sentiments, color=["#16a34a" if s >= 0 else "#dc2626" for s in sentiments])
    axes[0].axvline(0.0, color="#64748b", linewidth=0.8)
    axes[0].set_title("Weighted Social Sentiment")
    axes[0].set_xlabel("Sentiment Score")

    axes[1].barh(tickers, pred_changes, color=["#2563eb" if p >= 0 else "#ea580c" for p in pred_changes])
    axes[1].axvline(0.0, color="#64748b", linewidth=0.8)
    axes[1].set_title("Predicted Next-Session Move (%)")
    axes[1].set_xlabel("Predicted Change (%)")

    plt.tight_layout()
    chart_path = REPORTS_OUTPUT_DIR / f"report_{exchange.lower()}.png"
    fig.savefig(chart_path, dpi=150)
    plt.close(fig)
    return str(chart_path)


def generate_exchange_reports(
    sentiment_summary: List[Dict[str, Any]],
    predictions: List[Dict[str, Any]],
    evaluations: List[Dict[str, Any]],
    save_files: bool = True,
) -> Dict[str, Any]:
    """
    Generate exchange-wise reports (HKEX and KRX) ranking assets by social mentions,
    weighted sentiment, market direction, and predicted price movement.
    """
    sent_by_ticker = {row["ticker"]: row for row in sentiment_summary}
    pred_by_ticker = {row["ticker"]: row for row in predictions}
    eval_by_ticker: Dict[str, List[Dict[str, Any]]] = {}
    for ev in evaluations:
        eval_by_ticker.setdefault(ev["ticker"], []).append(ev)

    exchanges: Dict[str, Any] = {}
    for exchange in ("HKEX", "KRX"):
        exchange_assets = [a for a in ASSETS if a.exchange == exchange]
        rows: List[Dict[str, Any]] = []
        for asset in exchange_assets:
            s = sent_by_ticker.get(asset.ticker, {})
            p = pred_by_ticker.get(asset.ticker, {})

            mentions = int(s.get("mentions", 0))
            weighted_sent = float(s.get("weighted_sentiment", 0.0))
            pos_ratio = float(s.get("positive_ratio", 0.0))
            neg_ratio = float(s.get("negative_ratio", 0.0))
            direction = s.get("direction") or classify_direction(weighted_sent, pos_ratio, neg_ratio)

            rows.append(
                {
                    "ticker": asset.ticker,
                    "name": asset.name,
                    "exchange": exchange,
                    "currency": asset.currency,
                    "social_mentions": mentions,
                    "weighted_sentiment": round(weighted_sent, 4),
                    "direction": direction,
                    "last_close": p.get("last_close"),
                    "predicted_next_close": p.get("predicted_next_close"),
                    "predicted_change_pct": float(p.get("predicted_change_pct", 0.0) or 0.0),
                    "model_performance": eval_by_ticker.get(asset.ticker, []),
                }
            )

        ranked_by_mentions = sorted(rows, key=lambda r: r["social_mentions"], reverse=True)
        ranked_by_sentiment = sorted(rows, key=lambda r: r["weighted_sentiment"], reverse=True)
        ranked_by_predicted_move = sorted(rows, key=lambda r: abs(r["predicted_change_pct"]), reverse=True)
        bullish_assets = [r["ticker"] for r in rows if r["direction"] == "bullish"]
        bearish_assets = [r["ticker"] for r in rows if r["direction"] == "bearish"]

        chart_path = _generate_exchange_chart(exchange, ranked_by_sentiment) if save_files else None

        exchanges[exchange] = {
            "exchange": exchange,
            "asset_count": len(rows),
            "bullish_assets": bullish_assets,
            "bearish_assets": bearish_assets,
            "ranked_by_mentions": ranked_by_mentions,
            "ranked_by_sentiment": ranked_by_sentiment,
            "ranked_by_predicted_movement": ranked_by_predicted_move,
            "chart_path": chart_path,
        }

    report_payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "exchanges": exchanges,
    }

    if save_files:
        out_path: Path = REPORTS_OUTPUT_DIR / "latest_report.json"
        out_path.write_text(json.dumps(report_payload, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("Saved exchange-wise report to %s", out_path)

    return report_payload

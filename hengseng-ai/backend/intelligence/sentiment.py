"""Phase 5a: FinBERT sentiment analysis and engagement-weighted scoring."""

from __future__ import annotations

import logging
import math
from typing import Any, Dict, Iterable, List, Optional

import numpy as np
import pandas as pd

from config.settings import get_settings

logger = logging.getLogger(__name__)


def compute_engagement_weight(
    likes: int = 0,
    reposts: int = 0,
    views: int = 0,
    author_followers: int = 0,
) -> float:
    """Compute bounded engagement weight for a social post."""
    return (
        1.0
        + math.log1p(max(0, likes))
        + 1.5 * math.log1p(max(0, reposts))
        + 0.3 * math.log1p(max(0, views))
        + 0.2 * math.log1p(max(0, author_followers))
    )


class FinBERTSentimentAnalyzer:
    """Lazy-loaded FinBERT sentiment analyzer returning pos/neg/neu probabilities."""

    def __init__(self, model_name: Optional[str] = None, batch_size: int = 16) -> None:
        settings = get_settings()
        self.model_name = model_name or settings.finbert_model_name
        self.batch_size = batch_size
        self._tokenizer = None
        self._model = None
        self._device = "cpu"

    def _ensure_loaded(self) -> None:
        if self._model is not None and self._tokenizer is not None:
            return
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info("Loading FinBERT model '%s' on %s...", self.model_name, self._device)
        self._tokenizer = AutoTokenizer.from_pretrained(self.model_name)
        self._model = AutoModelForSequenceClassification.from_pretrained(self.model_name)
        self._model.to(self._device)
        self._model.eval()

    def score_texts(self, texts: Iterable[str]) -> List[Dict[str, float]]:
        """Score a sequence of texts, returning positive, negative, neutral, and net score."""
        text_list = [str(t or "").strip() for t in texts]
        if not text_list:
            return []

        self._ensure_loaded()
        import torch

        assert self._tokenizer is not None and self._model is not None
        id2label = {int(k): str(v).lower() for k, v in self._model.config.id2label.items()}

        # Resolve each output index to a sentiment class. Prefers explicit keyword
        # matches; falls back to the canonical finbert ordering (neg, neu, pos)
        # when a model exposes opaque labels like LABEL_0/1/2.
        canonical_order = ["negative", "neutral", "positive"]
        sorted_ids = sorted(id2label)
        index_class: Dict[int, str] = {}
        for idx in sorted_ids:
            label = id2label[idx]
            if "neg" in label:
                index_class[idx] = "negative"
            elif "pos" in label:
                index_class[idx] = "positive"
            elif "neu" in label or "neutral" in label:
                index_class[idx] = "neutral"
        # Assign remaining indices by canonical order position.
        unmapped = [idx for idx in sorted_ids if idx not in index_class]
        for idx, cls in zip(unmapped, canonical_order):
            index_class[idx] = cls

        results: List[Dict[str, float]] = []
        for start in range(0, len(text_list), self.batch_size):
            batch = text_list[start : start + self.batch_size]
            encoded = self._tokenizer(
                batch,
                padding=True,
                truncation=True,
                max_length=256,
                return_tensors="pt",
            ).to(self._device)

            with torch.no_grad():
                logits = self._model(**encoded).logits
                probs = torch.softmax(logits, dim=-1).cpu().numpy()

            for row in probs:
                prob_map = {"positive": 0.0, "negative": 0.0, "neutral": 0.0}
                for idx, val in enumerate(row):
                    cls = index_class.get(idx)
                    if cls:
                        prob_map[cls] = float(val)
                prob_map["sentiment_score"] = prob_map["positive"] - prob_map["negative"]
                results.append(prob_map)
        return results


def score_social_dataframe(
    social_df: pd.DataFrame,
    analyzer: Optional[FinBERTSentimentAnalyzer] = None,
) -> pd.DataFrame:
    """Attach FinBERT probabilities and engagement-weighted scores to social DataFrame."""
    if social_df is None or social_df.empty:
        return pd.DataFrame() if social_df is None else social_df.copy()

    df = social_df.copy()
    engine = analyzer or FinBERTSentimentAnalyzer()
    scores = engine.score_texts(df["text"].tolist())
    score_df = pd.DataFrame(scores)

    for col in ("positive", "negative", "neutral", "sentiment_score"):
        df[col] = score_df[col].values

    weights = [
        compute_engagement_weight(
            likes=int(r.get("likes", 0) or 0),
            reposts=int(r.get("reposts", 0) or 0),
            views=int(r.get("views", 0) or 0),
            author_followers=int(r.get("author_followers", 0) or 0),
        )
        for _, r in df.iterrows()
    ]
    df["engagement_weight"] = weights
    df["weighted_sentiment_score"] = df["sentiment_score"] * df["engagement_weight"]
    return df


def score_news_dataframe(
    news_df: pd.DataFrame,
    analyzer: Optional[FinBERTSentimentAnalyzer] = None,
) -> pd.DataFrame:
    """Attach FinBERT sentiment probabilities to news DataFrame."""
    if news_df is None or news_df.empty:
        return pd.DataFrame() if news_df is None else news_df.copy()

    df = news_df.copy()
    engine = analyzer or FinBERTSentimentAnalyzer()
    text_col = "text_for_sentiment" if "text_for_sentiment" in df.columns else "headline"
    scores = engine.score_texts(df[text_col].tolist())
    score_df = pd.DataFrame(scores)

    for col in ("positive", "negative", "neutral", "sentiment_score"):
        df[col] = score_df[col].values
    return df


def aggregate_weighted_sentiment(scored_df: pd.DataFrame) -> Dict[str, Any]:
    """Aggregate engagement-weighted sentiment metrics for a group of posts."""
    if scored_df is None or scored_df.empty:
        return {
            "mentions": 0,
            "unique_authors": 0,
            "weighted_sentiment": 0.0,
            "mean_positive": 0.0,
            "mean_negative": 0.0,
            "mean_neutral": 0.0,
            "positive_ratio": 0.0,
            "negative_ratio": 0.0,
            "total_engagement": 0.0,
        }

    weights = scored_df["engagement_weight"].to_numpy(dtype=float) if "engagement_weight" in scored_df else np.ones(len(scored_df))
    weight_sum = float(np.sum(weights)) or 1.0
    sentiment_col = scored_df["sentiment_score"] if "sentiment_score" in scored_df else pd.Series(0.0, index=scored_df.index)
    weighted_sent = float(np.sum(sentiment_col.to_numpy(dtype=float) * weights) / weight_sum)

    pos = scored_df["positive"] if "positive" in scored_df else pd.Series(0.0, index=scored_df.index)
    neg = scored_df["negative"] if "negative" in scored_df else pd.Series(0.0, index=scored_df.index)
    pos_count = int((pos > neg).sum())
    neg_count = int((neg > pos).sum())
    total = len(scored_df)

    # Unique-author counting: only possible when ingestion captured author identity.
    unique_authors = 0
    if "author" in scored_df.columns:
        authors = scored_df["author"].astype(str).str.strip().str.lower()
        unique_authors = int(authors[authors != ""].nunique())

    return {
        "mentions": total,
        "unique_authors": unique_authors,
        "weighted_sentiment": weighted_sent,
        "mean_positive": float(pos.mean()),
        "mean_negative": float(neg.mean()),
        "mean_neutral": float(scored_df["neutral"].mean()) if "neutral" in scored_df else 0.0,
        "positive_ratio": pos_count / total,
        "negative_ratio": neg_count / total,
        "total_engagement": float(weight_sum),
    }

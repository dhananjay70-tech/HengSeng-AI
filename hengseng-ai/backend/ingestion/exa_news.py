"""Phase 2: Financial news ingestion using the Exa API with strict anti-leakage filtering."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from exa_py import Exa

from config.assets import ASSETS, AssetConfig
from config.settings import RAW_DATA_DIR, get_settings

logger = logging.getLogger(__name__)


def _parse_published_utc(value: Any) -> Optional[datetime]:
    """Parse Exa publishedDate string into UTC datetime."""
    if not value:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        cleaned = value.strip()
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(cleaned)
            return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


class ExaNewsIngestor:
    """Fetches recent financial news for tracked HKEX & KRX assets via Exa."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        max_retries: int = 3,
        request_pause_seconds: float = 0.25,
    ) -> None:
        settings = get_settings()
        self.api_key = api_key or settings.exa_api_key
        self.max_retries = max_retries
        self.request_pause_seconds = request_pause_seconds
        self._client: Optional[Exa] = Exa(api_key=self.api_key) if self.api_key else None

    def _search_asset_news(
        self,
        asset: AssetConfig,
        start_utc: datetime,
        end_utc: datetime,
        num_results: int,
    ) -> List[Dict[str, Any]]:
        if self._client is None:
            raise RuntimeError("EXA_API_KEY is not configured.")

        query = f"{asset.name} {asset.ticker} stock financial news earnings"
        last_exc: Optional[Exception] = None

        for attempt in range(1, self.max_retries + 1):
            try:
                response = self._client.search_and_contents(
                    query,
                    type="auto",
                    num_results=num_results,
                    start_published_date=start_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    end_published_date=end_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    highlights={"num_sentences": 3},
                )
                results = getattr(response, "results", []) or []
                articles: List[Dict[str, Any]] = []
                for item in results:
                    pub_dt = _parse_published_utc(getattr(item, "published_date", None))
                    # Strict future-news leakage guard
                    if pub_dt is None or pub_dt > end_utc or pub_dt < start_utc:
                        continue

                    url = getattr(item, "url", "") or ""
                    title = (getattr(item, "title", "") or "").strip()
                    highlights_list = getattr(item, "highlights", None) or []
                    highlights_text = " ".join(str(h).strip() for h in highlights_list if str(h).strip())

                    if not title and not highlights_text:
                        continue

                    article_id = hashlib.sha256(f"{asset.ticker}|{url}".encode("utf-8")).hexdigest()[:24]
                    articles.append(
                        {
                            "article_id": article_id,
                            "ticker": asset.ticker,
                            "asset_name": asset.name,
                            "exchange": asset.exchange,
                            "headline": title,
                            "url": url,
                            "published_at_utc": pub_dt.isoformat(),
                            "highlights": highlights_text,
                        }
                    )
                return articles
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                backoff = 2 ** attempt
                logger.warning(
                    "Exa search failed for %s (attempt %d/%d): %s. Retrying in %ds.",
                    asset.ticker,
                    attempt,
                    self.max_retries,
                    exc,
                    backoff,
                )
                time.sleep(backoff)

        logger.error("Exa search exhausted retries for %s: %s", asset.ticker, last_exc)
        return []

    def fetch_all_assets_news(
        self,
        days_back: int = 10,
        num_results_per_asset: int = 10,
        as_of_utc: Optional[datetime] = None,
        save_raw: bool = True,
    ) -> List[Dict[str, Any]]:
        """Fetch recent news for all 10 tracked assets, preventing future-news leakage."""
        if not self.api_key:
            logger.warning("EXA_API_KEY is not set; skipping Exa financial news ingestion.")
            return []

        end_utc = as_of_utc or datetime.now(timezone.utc)
        start_utc = end_utc - timedelta(days=days_back)

        all_articles: List[Dict[str, Any]] = []
        seen_keys: set[str] = set()

        for asset in ASSETS:
            articles = self._search_asset_news(
                asset=asset,
                start_utc=start_utc,
                end_utc=end_utc,
                num_results=num_results_per_asset,
            )
            for article in articles:
                dedup_key = f"{article['ticker']}|{article['url']}"
                if dedup_key in seen_keys:
                    continue
                seen_keys.add(dedup_key)
                all_articles.append(article)
            time.sleep(self.request_pause_seconds)

        if save_raw and all_articles:
            out_path = RAW_DATA_DIR / f"news_raw_{end_utc.strftime('%Y%m%d_%H%M%S')}.json"
            out_path.write_text(json.dumps(all_articles, ensure_ascii=False, indent=2), encoding="utf-8")
            logger.info("Saved raw Exa news to %s", out_path)

        logger.info("Exa news ingestion complete: %d unique articles.", len(all_articles))
        return all_articles

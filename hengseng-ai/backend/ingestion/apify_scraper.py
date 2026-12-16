"""Phase 1: Apify social media ingestion for Hong Kong and South Korea sources."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from apify_client import ApifyClient

from config.settings import RAW_DATA_DIR, get_settings
from processing.ticker_mapping import identify_tickers

logger = logging.getLogger(__name__)


def _parse_utc_timestamp(value: Any) -> Optional[datetime]:
    """Parse an arbitrary timestamp value into a timezone-aware UTC datetime."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        # Handle seconds vs milliseconds epoch
        ts = float(value) / 1000.0 if float(value) > 1e12 else float(value)
        return datetime.fromtimestamp(ts, tz=timezone.utc)
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(cleaned)
            return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(cleaned, fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                continue
    return None


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _extract_first(item: Dict[str, Any], keys: tuple[str, ...], default: Any = None) -> Any:
    for key in keys:
        if key in item and item[key] not in (None, ""):
            return item[key]
    return default


def normalize_apify_item(
    item: Dict[str, Any],
    source: str,
    market: str,
) -> Optional[Dict[str, Any]]:
    """Normalize a raw Apify dataset item into the canonical social post schema."""
    text = _extract_first(
        item,
        ("text", "content", "message", "body", "title", "postText", "description"),
        default="",
    )
    if not isinstance(text, str) or not text.strip():
        return None
    text = text.strip()

    raw_ts = _extract_first(
        item,
        ("timestamp", "createdAt", "created_at", "publishedAt", "date", "time", "postedAt", "datetime", "writtenAt"),
    )
    dt_utc = _parse_utc_timestamp(raw_ts)
    if dt_utc is None:
        return None

    likes = _safe_int(_extract_first(item, ("likes", "likeCount", "likesCount", "like_count", "reactions", "upvotes"), 0))
    reposts = _safe_int(_extract_first(item, ("reposts", "repostCount", "forwards", "shares", "retweets"), 0))
    views = _safe_int(_extract_first(item, ("views", "viewCount", "viewsCount", "impressions"), 0))
    author_followers = _safe_int(
        _extract_first(item, ("author_followers", "authorFollowers", "followers", "subscribers", "memberCount"), 0)
    )
    author = str(
        _extract_first(
            item,
            ("author", "authorUsername", "author_username", "username", "user", "sender", "senderUsername", "channelTitle", "ownerUsername"),
            "",
        )
        or ""
    ).strip()

    raw_id = _extract_first(item, ("id", "postId", "messageId", "url"))
    if raw_id:
        post_id = f"{source}:{raw_id}"
    else:
        digest = hashlib.sha256(f"{source}|{dt_utc.isoformat()}|{text}".encode("utf-8")).hexdigest()[:24]
        post_id = f"{source}:{digest}"

    # Some actors (e.g. Naver Finance) carry explicit stockCode/stockName fields;
    # include them so ticker matching works even when the body omits the name.
    match_text = " ".join(
        part
        for part in (
            text,
            str(_extract_first(item, ("stockName", "stock_name", "companyName"), "") or ""),
            str(_extract_first(item, ("stockCode", "stock_code", "ticker", "symbol"), "") or ""),
        )
        if part
    )
    matched_tickers = identify_tickers(match_text)

    return {
        "post_id": post_id,
        "source": source,
        "market": market,
        "text": text,
        "timestamp_utc": dt_utc.isoformat(),
        "likes": likes,
        "reposts": reposts,
        "views": views,
        "author_followers": author_followers,
        "author": author,
        "tickers": matched_tickers,
        "url": _extract_first(item, ("url", "postUrl", "link"), ""),
    }


def deduplicate_posts(posts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Remove duplicate posts by post_id and normalized text+timestamp."""
    seen_ids: set[str] = set()
    seen_hashes: set[str] = set()
    unique: List[Dict[str, Any]] = []

    for post in posts:
        pid = post["post_id"]
        content_key = hashlib.sha256(
            f"{post['source']}|{post['text'].strip().lower()}".encode("utf-8")
        ).hexdigest()
        if pid in seen_ids or content_key in seen_hashes:
            continue
        seen_ids.add(pid)
        seen_hashes.add(content_key)
        unique.append(post)
    return unique


class ApifySocialScraper:
    """Client wrapper for scraping HK & KR social sources via configured Apify actors."""

    def __init__(self, api_token: Optional[str] = None, max_retries: int = 3) -> None:
        settings = get_settings()
        self.api_token = api_token or settings.apify_api_token
        self.settings = settings
        self.max_retries = max_retries
        self._client: Optional[ApifyClient] = ApifyClient(self.api_token) if self.api_token else None

    def _source_configs(self) -> List[Dict[str, str]]:
        return [
            {
                "source": "LIHKG",
                "market": "Hong Kong",
                "actor_id": self.settings.apify_lihkg_actor_id,
                "input_json": self.settings.apify_lihkg_input_json,
            },
            {
                "source": "Telegram",
                "market": "Hong Kong",
                "actor_id": self.settings.apify_telegram_hk_actor_id,
                "input_json": self.settings.apify_telegram_hk_input_json,
            },
            {
                "source": "Telegram",
                "market": "South Korea",
                "actor_id": self.settings.apify_telegram_kr_actor_id,
                "input_json": self.settings.apify_telegram_kr_input_json,
            },
            {
                "source": "Naver Finance",
                "market": "South Korea",
                "actor_id": self.settings.apify_naver_actor_id,
                "input_json": self.settings.apify_naver_input_json,
            },
        ]

    def _run_actor(self, actor_id: str, run_input: Dict[str, Any]) -> List[Dict[str, Any]]:
        if self._client is None:
            raise RuntimeError("APIFY_API_TOKEN is not configured.")

        last_exc: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                run = self._client.actor(actor_id).call(run_input=run_input)
                # Apify returns a run dict or pydantic Run model; tolerate both
                # camelCase (dict/alias) and snake_case attribute names.
                dataset_id = (
                    run.get("defaultDatasetId") or run.get("default_dataset_id")
                    if isinstance(run, dict)
                    else getattr(run, "defaultDatasetId", None)
                    or getattr(run, "default_dataset_id", None)
                )
                if not dataset_id:
                    return []
                items = list(self._client.dataset(dataset_id).iterate_items())
                return items
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                backoff = 2 ** attempt
                logger.warning(
                    "Apify actor %s failed (attempt %d/%d): %s. Retrying in %ds.",
                    actor_id,
                    attempt,
                    self.max_retries,
                    exc,
                    backoff,
                )
                time.sleep(backoff)
        raise RuntimeError(f"Apify actor {actor_id} failed after {self.max_retries} attempts: {last_exc}")

    def scrape_recent_posts(
        self,
        days_back: int = 10,
        as_of_utc: Optional[datetime] = None,
        save_raw: bool = True,
    ) -> List[Dict[str, Any]]:
        """Scrape last `days_back` days of social posts across configured Apify actors."""
        if not self.api_token:
            logger.warning("APIFY_API_TOKEN is not set; skipping Apify social scraping.")
            return []

        now_utc = as_of_utc or datetime.now(timezone.utc)
        cutoff_utc = now_utc - timedelta(days=days_back)

        raw_bundle: List[Dict[str, Any]] = []
        normalized_posts: List[Dict[str, Any]] = []

        for cfg in self._source_configs():
            actor_id = cfg["actor_id"].strip()
            if not actor_id:
                logger.info(
                    "No Apify actor configured for %s (%s); skipping.",
                    cfg["source"],
                    cfg["market"],
                )
                continue

            try:
                run_input = json.loads(cfg["input_json"] or "{}")
            except json.JSONDecodeError as exc:
                logger.error("Invalid JSON in Apify input for %s: %s", cfg["source"], exc)
                continue

            try:
                items = self._run_actor(actor_id, run_input)
            except Exception as exc:  # noqa: BLE001
                logger.error("Failed scraping %s (%s): %s", cfg["source"], cfg["market"], exc)
                continue

            raw_bundle.append({"source": cfg["source"], "market": cfg["market"], "items": items})
            for item in items:
                norm = normalize_apify_item(item, source=cfg["source"], market=cfg["market"])
                if norm is None:
                    continue
                post_dt = _parse_utc_timestamp(norm["timestamp_utc"])
                if post_dt is None or post_dt < cutoff_utc or post_dt > now_utc:
                    continue
                if not norm["tickers"]:
                    continue
                normalized_posts.append(norm)

        deduped = deduplicate_posts(normalized_posts)

        if save_raw and raw_bundle:
            out_path = RAW_DATA_DIR / f"social_raw_{now_utc.strftime('%Y%m%d_%H%M%S')}.json"
            out_path.write_text(json.dumps(raw_bundle, ensure_ascii=False, indent=2), encoding="utf-8")
            logger.info("Saved raw social scrape to %s", out_path)

        logger.info("Apify ingestion complete: %d unique ticker-matched posts.", len(deduped))
        return deduped


def load_raw_social_posts(file_path: Path) -> List[Dict[str, Any]]:
    """Load previously saved raw social JSON file."""
    data = json.loads(file_path.read_text(encoding="utf-8"))
    return data if isinstance(data, list) else []

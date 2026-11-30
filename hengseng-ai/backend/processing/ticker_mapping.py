"""Ticker and company alias mapping for Hong Kong and South Korea assets."""

from __future__ import annotations

import re
from typing import Dict, List, Pattern, Tuple

from config.assets import ASSETS, AssetConfig


def _contains_non_ascii(text: str) -> bool:
    return any(ord(ch) > 127 for ch in text)


def _build_alias_patterns() -> List[Tuple[str, Pattern[str] | str, bool]]:
    """Precompile regex patterns for ASCII aliases and exact substring checks for CJK/KR."""
    patterns: List[Tuple[str, Pattern[str] | str, bool]] = []
    for asset in ASSETS:
        for alias in asset.aliases:
            if _contains_non_ascii(alias):
                patterns.append((asset.ticker, alias, True))
            else:
                escaped = re.escape(alias)
                regex = re.compile(rf"(?<![A-Za-z0-9]){escaped}(?![A-Za-z0-9])", re.IGNORECASE)
                patterns.append((asset.ticker, regex, False))
    return patterns


_ALIAS_PATTERNS = _build_alias_patterns()


def identify_tickers(text: str) -> List[str]:
    """Identify all canonical tracked tickers mentioned in a text string."""
    if not text or not isinstance(text, str):
        return []

    matched: List[str] = []
    seen: set[str] = set()
    for ticker, matcher, is_substring in _ALIAS_PATTERNS:
        if ticker in seen:
            continue
        if is_substring:
            if isinstance(matcher, str) and matcher in text:
                seen.add(ticker)
                matched.append(ticker)
        else:
            if isinstance(matcher, Pattern) and matcher.search(text):
                seen.add(ticker)
                matched.append(ticker)
    return matched


def map_alias_to_asset(alias_or_ticker: str) -> AssetConfig | None:
    """Resolve a single ticker or company alias to its AssetConfig."""
    if not alias_or_ticker:
        return None
    cleaned = alias_or_ticker.strip().lower()
    for asset in ASSETS:
        if asset.ticker.lower() == cleaned or asset.name.lower() == cleaned:
            return asset
        if any(a.lower() == cleaned for a in asset.aliases):
            return asset
    return None


def get_alias_lookup_table() -> Dict[str, str]:
    """Return mapping of lowercase alias -> canonical ticker."""
    table: Dict[str, str] = {}
    for asset in ASSETS:
        table[asset.ticker.lower()] = asset.ticker
        table[asset.name.lower()] = asset.ticker
        for alias in asset.aliases:
            table[alias.lower()] = asset.ticker
    return table

"""Phase 6a: Gemini structured extraction for trading positions and investor-mentioned S/R levels."""

from __future__ import annotations

import json
import logging
import time
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from config.settings import get_settings

logger = logging.getLogger(__name__)


class PostIntelligenceExtraction(BaseModel):
    """Structured output schema for Gemini extraction on a social post."""

    position: Literal["long", "short", "none", "unclear"] = Field(
        description="Explicit or implied trading position stated by the author."
    )
    investor_mentioned_support: List[float] = Field(
        default_factory=list,
        description="Numeric support price levels explicitly mentioned by the investor (opinions only).",
    )
    investor_mentioned_resistance: List[float] = Field(
        default_factory=list,
        description="Numeric resistance price levels explicitly mentioned by the investor (opinions only).",
    )
    confidence: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Confidence in the extraction between 0 and 1.",
    )
    rationale: str = Field(
        default="",
        description="Brief 1-sentence justification grounded in the post text.",
    )


class GeminiIntelligenceExtractor:
    """Extracts structured trading positions and investor-mentioned S/R levels via Gemini."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        max_retries: int = 3,
    ) -> None:
        settings = get_settings()
        self.api_key = api_key or settings.gemini_api_key
        self.model_name = model_name or settings.gemini_model_name
        self.max_retries = max_retries
        self._client = None
        if self.api_key:
            from google import genai

            self._client = genai.Client(api_key=self.api_key)

    def extract_from_post(self, text: str, ticker: str) -> PostIntelligenceExtraction:
        """Extract position and investor-mentioned support/resistance from a single post."""
        if not text or not text.strip():
            return PostIntelligenceExtraction(position="unclear", confidence=0.0, rationale="Empty text.")

        if self._client is None:
            logger.debug("GEMINI_API_KEY not set; returning unclear extraction for %s.", ticker)
            return PostIntelligenceExtraction(
                position="unclear",
                confidence=0.0,
                rationale="GEMINI_API_KEY not configured.",
            )

        from google.genai import types

        prompt = (
            f"Analyze the following retail/social finance post about {ticker}.\n"
            "Extract:\n"
            "1. The author's stated or implied trading position: 'long', 'short', 'none', or 'unclear'.\n"
            "2. Any numeric support or resistance price levels explicitly mentioned by the author.\n"
            "Do NOT invent price levels that are not in the text.\n\n"
            f"Post:\n{text}"
        )

        last_exc: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = self._client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=PostIntelligenceExtraction,
                        temperature=0.0,
                    ),
                )
                raw_json = response.text or "{}"
                data = json.loads(raw_json)
                return PostIntelligenceExtraction.model_validate(data)
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                backoff = 2 ** attempt
                logger.warning(
                    "Gemini extraction failed for %s (attempt %d/%d): %s. Retrying in %ds.",
                    ticker,
                    attempt,
                    self.max_retries,
                    exc,
                    backoff,
                )
                time.sleep(backoff)

        logger.error("Gemini extraction failed after retries for %s: %s", ticker, last_exc)
        return PostIntelligenceExtraction(
            position="unclear",
            confidence=0.0,
            rationale=f"Extraction error: {last_exc}",
        )

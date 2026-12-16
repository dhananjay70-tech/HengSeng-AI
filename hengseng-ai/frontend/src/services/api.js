const RAW_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001";
export const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, "");

/**
 * Perform an HTTP JSON request against the FastAPI backend.
 * Throws a descriptive Error when the backend is unreachable or returns an error status.
 */
async function requestJson(path, options = {}) {
  const url = `${API_BASE_URL}${path}`;
  const controller = new AbortController();
  const timeoutMs = options.timeoutMs ?? 15000;
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(url, {
      ...options,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
    });

    if (!response.ok) {
      let detail = `HTTP ${response.status}`;
      try {
        const errBody = await response.json();
        if (errBody?.detail) {
          detail = typeof errBody.detail === "string" ? errBody.detail : JSON.stringify(errBody.detail);
        }
      } catch {
        // Keep HTTP status message
      }
      throw new Error(`API error (${response.status}): ${detail}`);
    }

    return await response.json();
  } catch (err) {
    if (err.name === "AbortError") {
      throw new Error(`Request to ${path} timed out. Verify backend is running at ${API_BASE_URL}.`);
    }
    if (err instanceof TypeError) {
      throw new Error(`Unable to reach backend at ${API_BASE_URL}. Make sure FastAPI is running.`);
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

export function fetchHealth() {
  return requestJson("/health");
}

export function fetchAssets(exchange = "") {
  const query = exchange && exchange !== "ALL" ? `?exchange=${encodeURIComponent(exchange)}` : "";
  return requestJson(`/api/market/assets${query}`);
}

export function fetchPrices(ticker = "", limit = 60) {
  const params = new URLSearchParams();
  if (ticker) params.set("ticker", ticker);
  if (limit) params.set("limit", String(limit));
  const qs = params.toString();
  return requestJson(`/api/market/prices${qs ? `?${qs}` : ""}`);
}

export function fetchSentiment({ ticker = "", exchange = "" } = {}) {
  const params = new URLSearchParams();
  if (ticker) params.set("ticker", ticker);
  if (exchange && exchange !== "ALL") params.set("exchange", exchange);
  const qs = params.toString();
  return requestJson(`/api/sentiment${qs ? `?${qs}` : ""}`);
}

export function fetchPredictions(ticker = "") {
  const query = ticker ? `?ticker=${encodeURIComponent(ticker)}` : "";
  return requestJson(`/api/predictions${query}`);
}

export function fetchReports(exchange = "") {
  const query = exchange && exchange !== "ALL" ? `?exchange=${encodeURIComponent(exchange)}` : "";
  return requestJson(`/api/reports${query}`);
}

export function triggerPipeline(payload = {}) {
  return requestJson("/api/pipeline/run", {
    method: "POST",
    timeoutMs: 120000,
    body: JSON.stringify({
      days_back: 10,
      price_period: "6mo",
      run_finbert: true,
      run_gemini: false,
      run_evaluation: true,
      persist_db: false,
      ...payload,
    }),
  });
}

/**
 * Fetch and merge assets, latest sentiment, latest prices, predictions, and evaluations.
 */
export async function fetchMarketSnapshot(exchange = "ALL") {
  const [healthRes, assetsRes, sentimentRes, predictionsRes, pricesRes] = await Promise.all([
    fetchHealth(),
    fetchAssets(exchange),
    fetchSentiment({ exchange }),
    fetchPredictions(),
    fetchPrices("", 2),
  ]);

  const assets = assetsRes?.assets || [];
  const sentimentList = sentimentRes?.sentiment || [];
  const predictions = predictionsRes?.predictions || [];
  const evaluations = predictionsRes?.evaluations || [];
  const reconciliations = predictionsRes?.reconciliations || [];
  const prices = pricesRes?.prices || [];

  const sentimentByTicker = new Map(sentimentList.map((s) => [s.ticker, s]));
  const predictionByTicker = new Map(predictions.map((p) => [p.ticker, p]));

  const latestPriceByTicker = new Map();
  for (const row of prices) {
    const prev = latestPriceByTicker.get(row.ticker);
    if (!prev || String(row.session_date) >= String(prev.session_date)) {
      latestPriceByTicker.set(row.ticker, row);
    }
  }

  const mergedAssets = assets.map((asset) => {
    const sent = sentimentByTicker.get(asset.ticker) || null;
    const pred = predictionByTicker.get(asset.ticker) || null;
    const priceRow = latestPriceByTicker.get(asset.ticker) || null;

    return {
      ...asset,
      current_price: pred?.last_close ?? priceRow?.close ?? null,
      price_session_date: pred?.as_of_session_date ?? priceRow?.session_date ?? null,
      mentions: sent?.mentions ?? 0,
      weighted_sentiment: sent?.weighted_sentiment ?? null,
      news_sentiment: sent?.news_sentiment ?? null,
      news_count: sent?.news_count ?? 0,
      positive_ratio: sent?.positive_ratio ?? null,
      negative_ratio: sent?.negative_ratio ?? null,
      direction: sent?.direction ?? null,
      technical_support: sent?.technical_support ?? null,
      technical_resistance: sent?.technical_resistance ?? null,
      pivot_point: sent?.pivot_point ?? null,
      support_levels: sent?.support_levels ?? [],
      resistance_levels: sent?.resistance_levels ?? [],
      predicted_next_close: pred?.predicted_next_close ?? null,
      predicted_change_pct: pred?.predicted_change_pct ?? null,
      predicted_direction: pred?.predicted_direction ?? null,
      model_variant: pred?.model_variant ?? null,
      generated_at_utc: pred?.generated_at_utc ?? null,
    };
  });

  return {
    health: healthRes,
    assets: mergedAssets,
    predictions,
    evaluations,
    reconciliations,
  };
}

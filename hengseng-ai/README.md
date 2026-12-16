# HengSeng AI

Institutional-grade **social sentiment + news intelligence terminal** for Hong Kong (HKEX) and South Korea (KRX) equities, with next-trading-session price predictions, walk-forward model evaluation, and per-exchange intelligence reports.

- **Frontend:** React + Vite — dark glassmorphism quant terminal (`frontend/`)
- **Backend:** FastAPI + pandas + XGBoost/FinBERT (`backend/`)
- **Tracked universe:** 10 large-cap names — 0700.HK Tencent, 9988.HK Alibaba, 0005.HK HSBC, 1299.HK AIA, 3690.HK Meituan; 005930.KS Samsung, 000660.KS SK Hynix, 035420.KS NAVER, 035720.KS Kakao, 005380.KS Hyundai (`backend/config/assets.py`)

---

## Architecture

```
Apify actors ──┐                     ┌── yfinance ──┐
 (LIHKG, TG-HK,│                     │   OHLCV      │
  TG-KR, Naver)│   Exa News API      └──────┬───────┘
              ▼                            ▼
        raw JSON/CSV  ──►  clean → session-align (UTC, leak-free)
                                            │
              ┌─────────────────────────────┤
              ▼                             ▼
      FinBERT sentiment              feature matrix
      (social + news scores)         (price + sentiment)
                                            │
                          ┌─────────────────┼──────────────────┐
                          ▼                 ▼                  ▼
                   XGBoost / Linear   next-session n+1    walk-forward
                   models (3 variants) predictions      evaluation (4 variants)
                          │                 │                  │
                          └────────► FastAPI (/api/*) ◄────────┘
                                        │
                                   React terminal
```

Data flows one direction: ingestion → cleaning → UTC session alignment → sentiment scoring → feature engineering → train/predict/evaluate → JSON/CSV artifacts → API → UI. MongoDB (Atlas) is optional; PostgreSQL persistence is opt-in via `persist_db=true`.

---

## Setup

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
cp .env.example .env            # fill in APIFY_API_TOKEN, EXA_API_KEY, etc.
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

### Frontend

```bash
cd frontend
npm install
npm run dev                     # http://127.0.0.1:5173 (proxies to :8001)
npm run build                   # production build → dist/
```

### Run the pipeline

```bash
# via API (from the UI "Run Pipeline" button or):
curl -X POST http://127.0.0.1:8001/api/pipeline/run -H "Content-Type: application/json" -d "{\"run_gemini\":false}"

# or directly:
cd backend && python -c "from app.pipeline import run_full_pipeline; run_full_pipeline(run_gemini=False)"
```

---

## API documentation

Base URL: `http://127.0.0.1:8001`

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness, market session status, integration flags, Mongo status, `data_freshness` (last social/news/price/prediction timestamps, latest price session) |
| GET | `/api/market/assets?exchange=` | Tracked asset universe (HKEX/KRX filter) |
| GET | `/api/market/prices?ticker=&limit=` | OHLCV history from processed store |
| GET | `/api/sentiment?ticker=&exchange=` | Aggregated weighted sentiment, direction, news stats, technical S/R per asset |
| GET | `/api/predictions?ticker=` | Next-session predictions (with `reconciliation_status`, feature snapshot) + walk-forward evaluations + reconciliations |
| GET | `/api/reports?exchange=` | Latest per-exchange intelligence report |
| GET | `/api/news?ticker=&exchange=&limit=` | Scored Exa news articles (newest first) |
| GET | `/api/social?ticker=&exchange=&limit=` | Scored social posts (empty until Apify quota allows) |
| POST | `/api/pipeline/run` | Trigger full pipeline (`days_back`, `price_period`, `run_finbert`, `run_gemini`, `run_evaluation`, `persist_db`) |

CORS allows `http://localhost:5173` and `http://127.0.0.1:5173`.

---

## Data ingestion

| Source | Market | Mechanism | Actor / API |
|---|---|---|---|
| LIHKG | HKEX | Apify `claude_code_reviewer/lihkg-scraper-en` — finance board (catId 15) + ticker keywords | `*_INPUT_JSON` in `.env` |
| Telegram HK | HKEX | Apify `agentsgearbox/telegram-channel-scraper` — public channels (e.g. `hksharkstock`) | `APIFY_TELEGRAM_HK_INPUT_JSON` |
| Telegram KR | KRX | Same actor — KR finance channels (`samsung_macro`, `jw_tech`, `semirae`, `chinadagudong`) | `APIFY_TELEGRAM_KR_INPUT_JSON` |
| Naver Finance | KRX | Apify `hgservices/naver-stock-discussion-scraper` — `{"stocks":["005930",...]}` | `APIFY_NAVER_INPUT_JSON` |
| Exa | both | `exa_py` news search per ticker, 10-day window, dedup by URL hash | `EXA_API_KEY` |
| yfinance | both | OHLCV `6mo` daily | no key |

Social/news timestamps are aligned to exchange sessions in UTC: an event joins the session whose close is the first close *after* the event; post-close events become `NEXT_SESSION` and only feed the live n+1 row — preventing look-ahead.

---

## ML methodology

- **Features** (`features/feature_engineering.py`): returns (1/3/5d), volume change, 5/10d volatility, RSI-14, SMA/EMA ratios, MACD (+signal/hist), high-low spread + sentiment features (weighted social/news scores, mention counts, sentiment change).
- **Models** (`models/train.py`): XGBoost regressors — `price_only`, `sentiment_only`, `combined` — plus `combined_linear` (Linear Regression). LightGBM optional (not installed).
- **Prediction**: n+1 next-session close from the latest session's feature row.
- **Validation** (`models/evaluate.py`): expanding-window walk-forward — train `[0:t)`, predict `t`; metrics MAE, RMSE, MAPE, directional accuracy vs naive last-close baseline.
- **Reconciliation** (`app/pipeline.py`): each prior prediction is compared to the first actual later close (abs/pct error, direction correctness) once price data catches up.

### Honest validation result (2026-12-17 run)

**No model variant beats the naive last-close baseline on MAE/RMSE for any of the 10 assets.** Mean MAPE: baseline 1.59% (HKEX) / 2.95% (KRX); best model `combined_linear` 2.19% / 3.69%. Directional accuracy ~44–58% vs ~1% for the always-flat baseline. Sentiment-only models are worst (MAPE 8–30%) — sentiment alone cannot predict price *levels*. Treat outputs as directional signals, not price forecasts. See `backend/data/reports/MODEL_COMPARISON.png`, `MODEL_COMPARISON.csv`, `FINAL_AUDIT_REPORT.md`.

---

## Known limitations

- **Apify quota**: monthly usage hard limit currently exhausted; social ingestion verified (114 matched posts) but paused until reset/upgrade.
- **Sentiment sparsity**: only ~41/1260 feature rows have news; social features were zero in the last run.
- **Price latency**: yfinance lags ~1 session — reconciliation of the latest predictions is `PENDING` until the 2026-12-16 close is published.
- **MongoDB Atlas**: TLS handshake fails from this network (likely IP allowlist); app runs fully on CSV/JSON artifacts.
- **GEMINI_API_KEY** empty — Gemini position extraction disabled by default.
- Predictions predict absolute next close; returns-based targets may improve relative skill.

---

## Security

- `.env` is git-ignored and **must never be committed** — it contains live API tokens and DB credentials. `.env.example` holds placeholders only.
- No secrets in source; all keys read via `config/settings.py` (pydantic-settings).

---

## Demo

1. `cd backend && .venv\Scripts\python -m uvicorn app.main:app --port 8001`
2. `cd frontend && npm run dev` → open http://127.0.0.1:5173
3. Dashboard shows KPI strip, system health, sentiment charts; Analytics shows walk-forward tables + model comparison; Market Analysis shows per-exchange reports.
4. Click **Run Pipeline** (top bar) to re-ingest — requires Apify quota for social posts.

## Tests

```bash
cd backend && .venv\Scripts\python -m pytest tests -q   # 9 tests
cd frontend && npm run build                          # production build
```

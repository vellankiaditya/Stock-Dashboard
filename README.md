# Stock Dashboard — India Sector Stock Ranking

Streamlit dashboard: pick sectors (**Power & Energy** and **Pharma pre-selected**) → see every stock ranked → **click a stock** to see why it's chosen over its sector peers.

## Run

```bash
./.venv/bin/streamlit run app.py
```

Opens at http://localhost:8501.

## Flow

1. **Choose sectors** (multi-select; Power & Energy + Pharmaceuticals & Healthcare are defaults)
2. **Sector performance table** — avg 1Y return, best 1Y return, best stock, avg score per sector
3. **Full ranked table** — all stocks with their sector, ranked by composite score (or any single metric)
4. **Click a row** → drill-down panel shows:
   - Sector rank badge (e.g. #3 / 10)
   - "Why this stock over the others?" — metric-by-metric peer comparison
   - KPIs: 1Y Return, Revenue YoY, Earnings YoY, Op. Margin, Debt % of MCap, P/E
   - 🏰 Moat & competitive advantage (rule-based signals + curated franchise notes)
   - 📰 Recent company news headlines
   - 📋 Expandable full research notes (fundamentals, risk flags, verdict)
5. **📝 Stock notes** — expandable notes for every stock in the list, no selection needed

## Files

- `app.py` — Streamlit UI (multi-sector picker, sector performance, ranked table, click drill-down)
- `universe.py` — sector→NSE ticker mapping, metric definitions, composite weights
- `data_fetcher.py` — yfinance fetcher (`.NS` tickers), parallel threads, 6h disk cache in `.cache/`; fetches price history, fundamentals (revenue/earnings YoY, margins, debt %), and news
- `analyzer.py` — metric normalization, composite scoring, ranking, rationale + peer-comparison generators
- `notes.py` — moat detection (rule-based + curated franchise notes) and full per-stock research notes

## Notes

- First load of a sector takes ~5-10s (parallel fetch of 10 stocks); then cached 6h.
- Rank by composite score (weighted: 1Y/6M returns, ROE, margins, P/E, D/E, volatility) or any single metric.
- Educational use only — not investment advice.

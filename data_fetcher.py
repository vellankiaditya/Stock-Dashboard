"""Fetch price history and fundamentals for NSE stocks via yfinance, with disk caching."""
import json
import math
import os
import time
from datetime import datetime
from typing import List, Optional

import numpy as np
import pandas as pd
import yfinance as yf

CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".cache")
CACHE_TTL_SECONDS = 6 * 60 * 60  # 6 hours


def _cache_path(key: str) -> str:
    os.makedirs(CACHE_DIR, exist_ok=True)
    return os.path.join(CACHE_DIR, f"{key}.json")


def _read_cache(key: str):
    path = _cache_path(key)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r") as f:
            payload = json.load(f)
        if time.time() - payload.get("ts", 0) > CACHE_TTL_SECONDS:
            return None
        return payload.get("data")
    except Exception:
        return None


def _write_cache(key: str, data) -> None:
    try:
        with open(_cache_path(key), "w") as f:
            json.dump({"ts": time.time(), "data": data}, f)
    except Exception:
        pass


def _safe(v):
    """Convert NaN/inf to None for JSON serialization."""
    if v is None:
        return None
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def fetch_stock_data(ticker: str) -> Optional[dict]:
    """Fetch one stock's price history + fundamentals. Returns dict or None on failure."""
    cached = _read_cache(f"stock_{ticker}")
    # Ignore cache entries created before the deep-fundamentals/news fields existed
    if cached is not None and "news" in cached and "revenue_yoy" in cached:
        return cached

    try:
        tk = yf.Ticker(ticker)
        hist = tk.history(period="2y")
        if hist is None or hist.empty or len(hist) < 60:
            return None

        close = hist["Close"].dropna()
        info = tk.info or {}

        def pct_change(days: int) -> Optional[float]:
            if len(close) <= days:
                return None
            return _safe((close.iloc[-1] / close.iloc[-1 - days] - 1) * 100)

        data = {
            "ticker": ticker,
            "name": info.get("longName") or info.get("shortName") or ticker.replace(".NS", ""),
            "last_price": _safe(close.iloc[-1]),
            "return_1y": pct_change(252),
            "return_6m": pct_change(126),
            "return_3m": pct_change(63),
            "pe_ratio": _safe(info.get("trailingPE")),
            "pb_ratio": _safe(info.get("priceToBook")),
            "market_cap_cr": _safe(info.get("marketCap") / 1e7 if info.get("marketCap") else None),
            "roe": _safe(info.get("returnOnEquity") * 100 if info.get("returnOnEquity") else None),
            "profit_margin": _safe(info.get("profitMargins") * 100 if info.get("profitMargins") else None),
            "debt_to_equity": _safe(info.get("debtToEquity") / 100 if info.get("debtToEquity") else None),
            "volatility": _safe(close.pct_change().std() * math.sqrt(252) * 100),
            "rsi": None,
            "high_52w": _safe(close.max()),
            "fetched_at": datetime.now().isoformat(),
        }

        # RSI(14) via Wilder's smoothing
        delta = close.diff().dropna()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)
        avg_gain = gain.ewm(alpha=1 / 14, min_periods=14).mean()
        avg_loss = loss.ewm(alpha=1 / 14, min_periods=14).mean()
        rs = avg_gain / avg_loss
        data["rsi"] = _safe(100 - (100 / (1 + rs.iloc[-1])) if not math.isnan(rs.iloc[-1]) else None)

        data["from_52w_high"] = _safe((1 - close.iloc[-1] / data["high_52w"]) * 100 if data["high_52w"] else None)

        # --- Deep fundamentals: revenue/earnings growth, debt %, margins ---
        try:
            fin = tk.income_stmt
            if fin is not None and not fin.empty:
                rev_keys = ["Total Revenue", "Operating Revenue"]
                rev_rows = [fin.loc[k] for k in rev_keys if k in fin.index]
                if rev_rows:
                    rev = rev_rows[0].dropna().sort_index()  # oldest -> newest
                    if len(rev) >= 2:
                        data["revenue_yoy"] = _safe((rev.iloc[-1] / rev.iloc[-2] - 1) * 100)
                    if len(rev) >= 3:
                        cagr = (rev.iloc[-1] / rev.iloc[0]) ** (1 / (len(rev) - 1)) - 1
                        data["revenue_cagr_3y"] = _safe(cagr * 100)
                ei = fin.index.get_indexer(["Net Income"])[0]
                if ei >= 0:
                    ni = fin.iloc[ei].dropna().sort_index()
                    if len(ni) >= 2 and ni.iloc[-2] != 0:
                        data["earnings_yoy"] = _safe((ni.iloc[-1] / abs(ni.iloc[-2]) - 1) * 100)
        except Exception:
            pass

        data["operating_margin"] = _safe(info.get("operatingMargins") * 100 if info.get("operatingMargins") else None)
        data["ebitda_margin"] = _safe(info.get("ebitdaMargins") * 100 if info.get("ebitdaMargins") else None)

        # Debt as % of market cap (total debt incl. short-term)
        try:
            total_debt = info.get("totalDebt")
            if total_debt and info.get("marketCap"):
                data["debt_pct_mcap"] = _safe(total_debt / info["marketCap"] * 100)
        except Exception:
            pass

        data["free_cash_flow_cr"] = _safe(info.get("freeCashflow") / 1e7 if info.get("freeCashflow") else None)

        # --- News (last ~8 headlines) ---
        try:
            news_items = tk.news or []
            articles = []
            for n in news_items[:8]:
                content = n.get("content", n)
                title = content.get("title") or n.get("title")
                link = (content.get("canonicalUrl", {}) or {}).get("url") or n.get("link")
                pub = (content.get("pubDate") or n.get("providerPublishTime"))
                if title:
                    articles.append({"title": title, "link": link, "published": str(pub)[:16] if pub else None})
            data["news"] = articles
        except Exception:
            data["news"] = []

        _write_cache(f"stock_{ticker}", data)
        return data
    except Exception:
        return None


def fetch_sector_data(tickers: List[str], max_workers: int = 10) -> pd.DataFrame:
    """Fetch data for a list of tickers in parallel, return DataFrame with one row per stock."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    rows = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(fetch_stock_data, t): t for t in tickers}
        for fut in as_completed(futures):
            d = fut.result()
            if d is not None:
                rows.append(d)
    return pd.DataFrame(rows)

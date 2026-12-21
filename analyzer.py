"""Metric normalization, composite scoring, ranking, and rationale generation."""
import numpy as np
import pandas as pd

from universe import COMPOSITE_WEIGHTS, METRICS


def _normalize(series: pd.Series, higher_is_better: bool) -> pd.Series:
    """Min-max normalize to 0-100. Handles inverted metrics."""
    s = series.astype(float)
    valid = s.dropna()
    if valid.empty or valid.max() == valid.min():
        return pd.Series(np.nan, index=s.index)
    norm = (s - valid.min()) / (valid.max() - valid.min()) * 100
    if not higher_is_better:
        norm = 100 - norm
    return norm


def compute_scores(df: pd.DataFrame) -> pd.DataFrame:
    """Add normalized metric columns and composite score."""
    df = df.copy()
    for key, (_, _, higher_better) in METRICS.items():
        if key in df.columns:
            df[f"n_{key}"] = _normalize(df[key], higher_better)

    score_parts = []
    for key, weight in COMPOSITE_WEIGHTS.items():
        col = f"n_{key}"
        if col in df.columns:
            score_parts.append(df[col] * weight)
    if score_parts:
        total_weight = sum(w for k, w in COMPOSITE_WEIGHTS.items() if f"n_{k}" in df.columns)
        df["composite_score"] = sum(score_parts) / total_weight
    else:
        df["composite_score"] = np.nan
    return df


def rank_stocks(df: pd.DataFrame, sort_by: str = "composite_score", top_n: int = 5) -> pd.DataFrame:
    """Return top-N stocks sorted by chosen metric (respecting direction)."""
    df = compute_scores(df)
    if sort_by != "composite_score" and sort_by in df.columns:
        higher_better = METRICS.get(sort_by, (None, None, True))[2]
        df = df.sort_values(sort_by, ascending=not higher_better, na_position="last")
    else:
        df = df.sort_values("composite_score", ascending=False, na_position="last")
    return df.head(top_n)


def _fmt(v, suffix="", decimals=1):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "n/a"
    return f"{v:.{decimals}f}{suffix}"


def generate_rationale(row: pd.Series) -> list[str]:
    """Generate 2-4 plain-English investment reasons from a stock's metrics."""
    reasons = []

    r1y = row.get("return_1y")
    if r1y is not None and not np.isnan(r1y):
        if r1y > 25:
            reasons.append(f"Delivered a strong **{_fmt(r1y, '%')}** return over the past year, showing solid momentum.")
        elif r1y > 0:
            reasons.append(f"Posted a positive **{_fmt(r1y, '%')}** 1-year return.")
        else:
            reasons.append(f"Down **{_fmt(r1y, '%')}** over 1 year — may appeal as a potential value entry if fundamentals hold.")

    roe = row.get("roe")
    if roe is not None and not np.isnan(roe):
        if roe > 18:
            reasons.append(f"High **ROE of {_fmt(roe, '%')}** — efficient at generating profits from shareholder capital.")
        elif roe > 10:
            reasons.append(f"Reasonable **ROE of {_fmt(roe, '%')}**.")

    pe = row.get("pe_ratio")
    if pe is not None and not np.isnan(pe):
        if pe < 15:
            reasons.append(f"Attractive valuation with a **P/E of {_fmt(pe)}** — cheap relative to earnings.")
        elif pe < 25:
            reasons.append(f"Moderate **P/E of {_fmt(pe)}** — valuation is in a reasonable band.")

    pm = row.get("profit_margin")
    if pm is not None and not np.isnan(pm) and pm > 15:
        reasons.append(f"Healthy **profit margin of {_fmt(pm, '%')}**, indicating pricing power and cost control.")

    de = row.get("debt_to_equity")
    if de is not None and not np.isnan(de):
        if de < 0.3:
            reasons.append(f"Low leverage (**D/E of {_fmt(de, 2)}**) — a resilient balance sheet.")
        elif de > 1.5:
            reasons.append(f"⚠️ Elevated debt (**D/E of {_fmt(de, 2)}**) — watch interest costs.")

    high = row.get("from_52w_high")
    if high is not None and not np.isnan(high):
        if high < 5:
            reasons.append(f"Trading within **{_fmt(high, '%')}** of its 52-week high — trend remains strong.")
        elif high > 20:
            reasons.append(f"Trading **{_fmt(high, '%')}** below its 52-week high — potential mean-reversion opportunity.")

    rsi = row.get("rsi")
    if rsi is not None and not np.isnan(rsi):
        if rsi > 70:
            reasons.append(f"⚠️ **RSI at {_fmt(rsi)}** — technically overbought; consider staged entry.")
        elif rsi < 30:
            reasons.append(f"**RSI at {_fmt(rsi)}** — oversold; momentum may be due for a bounce.")

    if not reasons:
        reasons.append("Limited metric data available for this stock — verify fundamentals before investing.")

    return reasons[:4]


def generate_peer_comparison(row: pd.Series, peers: pd.DataFrame) -> list[str]:
    """Explain why this stock ranks above its sector peers, based on metric-by-metric comparison.

    Args:
        row: The selected stock's metrics.
        peers: DataFrame of ALL stocks in the sector (including this one).
    """
    others = peers[peers["ticker"] != row["ticker"]]
    if others.empty:
        return generate_rationale(row)

    points = []
    wins = []

    def better(key: str, higher_better: bool) -> bool:
        mine = row.get(key)
        if mine is None or pd.isna(mine) or others[key].dropna().empty:
            return False
        return (mine > others[key].median()) if higher_better else (mine < others[key].median())

    # Performance wins
    if better("return_1y", True):
        med = others["return_1y"].median()
        points.append(
            f"**Outperforming the sector**: 1Y return of **{_fmt(row['return_1y'], '%')}** vs a peer median of {_fmt(med, '%')}."
        )
        wins.append("return_1y")

    # Quality wins
    if better("roe", True):
        points.append(
            f"**Best-in-class profitability**: ROE of **{_fmt(row['roe'], '%')}** vs peer median of {_fmt(others['roe'].median(), '%')}."
        )
        wins.append("roe")

    # Valuation wins
    if better("pe_ratio", False):
        points.append(
            f"**Cheaper than peers**: P/E of **{_fmt(row['pe_ratio'])}** vs peer median of {_fmt(others['pe_ratio'].median())} — you pay less per rupee of earnings."
        )
        wins.append("pe_ratio")

    # Balance sheet wins
    if better("debt_to_equity", False):
        points.append(
            f"**Stronger balance sheet**: Debt/Equity of **{_fmt(row['debt_to_equity'], 2)}** vs peer median of {_fmt(others['debt_to_equity'].median(), 2)}."
        )
        wins.append("debt_to_equity")

    # Momentum / technical wins
    if better("from_52w_high", False):
        points.append(
            f"**Strongest trend**: just **{_fmt(row['from_52w_high'], '%')}** below its 52-week high (peer median: {_fmt(others['from_52w_high'].median(), '%')} away)."
        )
        wins.append("from_52w_high")

    # Composite score gap vs next-ranked peer
    if "composite_score" in row.index and not np.isnan(row.get("composite_score", np.nan)):
        my_score = row["composite_score"]
        my_rank = int((peers["composite_score"] > my_score).sum()) + 1
        points.insert(0, f"**Ranked #{my_rank} of {len(peers)}** in the sector with a composite score of **{my_score:.0f}/100**.")

    if len(points) <= 1:
        points.append("Ranks near the top of its sector on the overall composite score, balancing growth, quality and valuation.")

    return points[:5]

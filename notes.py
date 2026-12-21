"""Moat detection and detailed per-stock research notes.

Moat detection is rule-based (from metrics) plus a curated dictionary of
well-known Indian franchise leaders. Curated notes are static qualitative
context — always verify against latest filings.
"""
from typing import List, Optional

import pandas as pd

# Curated moat notes for well-known Indian franchise businesses (ticker base -> note)
CURATED_MOATS = {
    "TCS": "Largest Indian IT services firm; deep enterprise relationships and 30+ year client tenures create high switching costs.",
    "INFY": "Global delivery model with marquee Fortune-500 clients; scale and brand in IT outsourcing.",
    "HDFCBANK": "India's premier private bank; low-cost deposit franchise and brand trust are hard to replicate.",
    "ICICIBANK": "Strong retail deposit franchise and digital leadership (iMobile); expanding market share profitably.",
    "SBIN": "India's largest bank by assets; unmatched branch network and government-bank status.",
    "HINDUNILVR": "Decades-old household brands (Surf Excel, Lifebuoy) with unmatched distribution reach across India.",
    "ITC": "Cigarette cash cow funds FMCG empire; hotels/paper add diversification. Enormous distribution moat.",
    "NESTLEIND": "Maggi, Nescafe and other iconic brands with pricing power in Indian kitchens.",
    "BRITANNIA": "Biscuit market leader with strong rural distribution and brand recall.",
    "RELIANCE": "Refining-to-retail-to-telecom conglomerate; Jio's network scale and retail footprint are structural advantages.",
    "MARUTI": "India's largest carmaker; service network and resale-value trust dominate buyer decisions.",
    "TATAMOTORS": "JLR luxury brand plus India CV leadership; strong EV-first-mover (Nexon EV, Tiago EV).",
    "SUNPHARMA": "World's largest generic dermatology player; specialty pipeline (Ilumya, Cequa) building a niche moat.",
    "DRREDDY": "US generics scale plus emerging branded generics in India.",
    "CIPLA": "Respiratory inhaler franchise (rare globally) and strong India branded-generics business.",
    "DIVISLAB": "Global API and custom-synthesis leader; one of the world's largest peptide plants.",
    "LT": "India's largest E&C player; execution track record and order book scale are the moat.",
    "ULTRACEMCO": "Largest Indian cement maker by capacity; premium brands and pan-India plant network.",
    "ASIANPAINT": "Decorative paint leader for decades; 70k+ dealer network and supply-chain edge beat global rivals.",
    "NTPC": "India's largest power generator; state-backed fuel security and long-term PPAs.",
    "POWERGRID": "Monopoly on inter-state transmission grid (~85% share); regulated returns are highly predictable.",
    "BHARTIARTL": "Airtel's spectrum depth and premium subscriber base; effective 3-player telecom oligopoly.",
    "HINDALCO": "Novelis (world's largest aluminium recycler) plus low-cost Indian aluminium smelting.",
    "TATASTEEL": "Brand 'Tata Steel' in India plus European operations; captive iron ore in some units.",
    "M&M": "Dominant tractor franchise and utility-vehicle brand (Scorpio, Thar); rural trust.",
    "BAJFINANCE": "Retail lending scale and distribution partnerships; digital underwriting edge.",
    "DLF": "India's largest listed realtor; land bank in prime NCR/Gurgaon locations.",
    "ADANIPORTS": "India's largest commercial ports operator with long concessions at key locations.",
    "APOLLOHOSP": "Largest private hospital chain in India; clinical talent and bed density in south India.",
    "SIEMENS": "Rail electrification and factory-automation technology edge in India.",
}


def detect_moats(row: pd.Series) -> List[str]:
    """Rule-based moat signals derived from the stock's metrics."""
    moats = []

    roe = row.get("roe")
    if roe is not None and not pd.isna(roe) and roe > 18:
        moats.append(f"**Sustained high ROE ({roe:.0f}%)** — usually signals a durable competitive advantage (brand, network effect, or franchise).")

    pm = row.get("profit_margin")
    opm = row.get("operating_margin")
    if pm is not None and not pd.isna(pm) and pm > 15:
        moats.append(f"**Pricing power** — net profit margin of {pm:.0f}% suggests the product isn't a pure commodity.")
    elif opm is not None and not pd.isna(opm) and opm > 20:
        moats.append(f"**Operating efficiency** — {opm:.0f}% operating margin indicates scale advantages.")

    de = row.get("debt_to_equity")
    if de is not None and not pd.isna(de) and de < 0.3:
        moats.append("**Self-funding business** — minimal debt means the moat doesn't depend on lenders' patience.")

    mcap = row.get("market_cap_cr")
    if mcap is not None and not pd.isna(mcap) and mcap > 100000:
        moats.append("**Scale leadership** — ₹1,00,000 Cr+ market cap; category leader effect.")

    return moats


def build_stock_notes(row: pd.Series, peers: pd.DataFrame) -> dict:
    """Build the full expandable research note for one stock.

    Returns dict with sections: fundamentals, moat, risks, verdict.
    """
    others = peers[peers["ticker"] != row["ticker"]]
    peer_med = {c: (others[c].median() if c in others.columns and not others.empty else None)
                for c in ["return_1y", "pe_ratio", "roe", "debt_to_equity", "revenue_yoy"]}

    def g(key, default="n/a"):
        v = row.get(key)
        return default if v is None or pd.isna(v) else v

    # --- Fundamentals section ---
    fundamentals = []

    rev = g("revenue_yoy")
    if rev != "n/a":
        verdict = "growing well" if rev > 10 else ("modest growth" if rev > 0 else "**shrinking**")
        med = peer_med.get("revenue_yoy")
        cmp_txt = f" (peer median: {med:.1f}%)" if med is not None and not pd.isna(med) else ""
        fundamentals.append(f"**Revenue YoY: {rev:.1f}%** — {verdict}{cmp_txt}.")

    ey = g("earnings_yoy")
    if ey != "n/a":
        verdict = "profit growth is strong" if ey > 12 else ("profits growing" if ey > 0 else "**profits declining**")
        fundamentals.append(f"**Earnings YoY: {ey:.1f}%** — {verdict}.")

    opm = g("operating_margin")
    if opm != "n/a":
        fundamentals.append(f"**Operating margin: {opm:.1f}%** — cash generated per ₹100 of sales before interest/tax.")

    pm = g("profit_margin")
    if pm != "n/a":
        fundamentals.append(f"**Net profit margin: {pm:.1f}%**.")

    debt_pct = g("debt_pct_mcap")
    de = g("debt_to_equity")
    if debt_pct != "n/a":
        risk_word = "comfortable" if debt_pct < 30 else ("manageable" if debt_pct < 60 else "**high — watch refinancing risk**")
        fundamentals.append(f"**Debt: {debt_pct:.0f}% of market cap** — {risk_word}.")
    if de != "n/a":
        fundamentals.append(f"**Debt-to-Equity: {de:.2f}** (peer median: {peer_med['debt_to_equity']:.2f})."
                            if peer_med.get("debt_to_equity") is not None and not pd.isna(peer_med.get("debt_to_equity"))
                            else f"**Debt-to-Equity: {de:.2f}**.")

    fcf = g("free_cash_flow_cr")
    if fcf != "n/a":
        sign = "positive" if fcf > 0 else "**negative** — company spends more cash than it generates"
        fundamentals.append(f"**Free cash flow: ₹{fcf:,.0f} Cr** — {sign}.")

    # --- Moat section ---
    moat_points = detect_moats(row)
    base = row["ticker"].replace(".NS", "")
    if base in CURATED_MOATS:
        moat_points.insert(0, f"**Known franchise**: {CURATED_MOATS[base]}")
    if not moat_points:
        moat_points.append("No strong moat signals from current metrics — likely a cyclical or commodity-linked business.")    # --- Risks section ---
    risks = []
    rsi = g("rsi")
    if rsi != "n/a" and rsi > 70:
        risks.append(f"Technically overbought (RSI {rsi:.0f}) — elevated entry risk.")
    de_v = row.get("debt_to_equity")
    if de_v is not None and not pd.isna(de_v) and de_v > 1.5:
        risks.append(f"High leverage (D/E {de_v:.2f}) — vulnerable in high-interest cycles.")
    ey_v = row.get("earnings_yoy")
    if ey_v is not None and not pd.isna(ey_v) and ey_v < -10:
        risks.append(f"Earnings fell {abs(ey_v):.0f}% YoY — check whether it's cyclical or structural.")
    pe_v = row.get("pe_ratio")
    if pe_v is not None and not pd.isna(pe_v) and pe_v > 45:
        risks.append(f"Rich valuation (P/E {pe_v:.0f}) — a lot of growth is already priced in.")
    high = row.get("from_52w_high")
    if high is not None and not pd.isna(high) and high > 25:
        risks.append(f"{high:.0f}% below 52-week high — market may be pricing in fundamental deterioration.")
    if not risks:
        risks.append("No major red flags from current metrics.")

    # --- One-line verdict ---
    score = row.get("composite_score")
    rank = int((peers["composite_score"] > score).sum()) + 1 if score is not None and not pd.isna(score) else None
    if rank:
        verdict = f"Ranks **#{rank} of {len(peers)}** in its sector on the composite score."
    else:
        verdict = "Composite score unavailable."

    return {
        "fundamentals": fundamentals,
        "moat": moat_points,
        "risks": risks,
        "verdict": verdict,
    }

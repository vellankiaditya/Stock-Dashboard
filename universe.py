# Sector → NSE stock universe (tickers use Yahoo Finance .NS suffix)
# Curated list of large/mid-cap liquid names per sector.

SECTORS = {
    "Information Technology": [
        "TCS.NS", "INFY.NS", "HCLTECH.NS", "WIPRO.NS", "TECHM.NS",
        "LTIM.NS", "PERSISTENT.NS", "COFORGE.NS", "MPHASIS.NS", "TATAELXSI.NS",
    ],
    "Banking & Financials": [
        "HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS", "KOTAKBANK.NS", "AXISBANK.NS",
        "BAJFINANCE.NS", "INDUSINDBK.NS", "BANKBARODA.NS", "PNB.NS", "IDFCFIRSTB.NS",
    ],
    "Pharmaceuticals & Healthcare": [
        "SUNPHARMA.NS", "DRREDDY.NS", "CIPLA.NS", "DIVISLAB.NS", "TORNTPHARM.NS",
        "APOLLOHOSP.NS", "MANKIND.NS", "ZYDUSLIFE.NS", "LUPIN.NS", "AUROPHARMA.NS",
    ],
    "Automobile": [
        "MARUTI.NS", "TMPV.NS", "TMCV.NS", "M&M.NS", "BAJAJ-AUTO.NS", "HEROMOTOCO.NS",
        "EICHERMOT.NS", "TVSMOTOR.NS", "ASHOKLEY.NS", "BOSCHLTD.NS",
    ],
    "FMCG & Consumer": [
        "HINDUNILVR.NS", "ITC.NS", "NESTLEIND.NS", "BRITANNIA.NS", "DABUR.NS",
        "GODREJCP.NS", "MARICO.NS", "TATACONSUM.NS", "COLPAL.NS", "VBL.NS",
    ],
    "Power & Energy": [
        "NTPC.NS", "POWERGRID.NS", "TATAPOWER.NS", "ADANIPOWER.NS", "ADANIGREEN.NS",
        "JSWENERGY.NS", "NHPC.NS", "SJVN.NS", "TORNTPOWER.NS", "CESC.NS",
    ],
    "Metals & Mining": [
        "TATASTEEL.NS", "JSWSTEEL.NS", "HINDALCO.NS", "VEDL.NS", "JINDALSTEL.NS",
        "SAIL.NS", "NMDC.NS", "COALINDIA.NS", "HINDZINC.NS", "APLAPOLLO.NS",
    ],
    "Infrastructure & Cement": [
        "LT.NS", "ULTRACEMCO.NS", "GRASIM.NS", "SIEMENS.NS", "ADANIPORTS.NS",
        "SHREECEM.NS", "AMBUJACEM.NS", "ACC.NS", "DALBHARAT.NS", "GMRAIRPORT.NS",
    ],
    "Telecom": [
        "BHARTIARTL.NS", "IDEA.NS", "INDUSTOWER.NS", "TATACOMM.NS", "HFCL.NS",
        "TEJASNET.NS", "ITI.NS", "RAILTEL.NS", "STLTECH.NS", "GTPL.NS",
    ],
    "Realty": [
        "DLF.NS", "GODREJPROP.NS", "OBEROIRLTY.NS", "PRESTIGE.NS", "PHOENIXLTD.NS",
        "BRIGADE.NS", "SOBHA.NS", "LODHA.NS", "NBCCINDIA.NS", "ANANTRAJ.NS",
    ],
}

# Metric definitions: key -> (label, group, higher_is_better)
METRICS = {
    "return_1y":      ("1Y Return (%)", "Performance", True),
    "return_6m":      ("6M Return (%)", "Performance", True),
    "return_3m":      ("3M Return (%)", "Performance", True),
    "pe_ratio":       ("P/E Ratio", "Valuation", False),
    "pb_ratio":       ("P/B Ratio", "Valuation", False),
    "market_cap_cr":  ("Market Cap (₹ Cr)", "Valuation", True),
    "roe":            ("ROE (%)", "Quality", True),
    "profit_margin":  ("Profit Margin (%)", "Quality", True),
    "debt_to_equity": ("Debt / Equity", "Quality", False),
    "volatility":     ("Volatility (%)", "Risk", False),
    "from_52w_high":  ("Below 52W High (%)", "Risk", False),
    "rsi":            ("RSI (14)", "Risk", True),
}

METRIC_GROUPS = {
    "Performance": ["return_1y", "return_6m", "return_3m"],
    "Valuation": ["pe_ratio", "pb_ratio", "market_cap_cr"],
    "Quality": ["roe", "profit_margin", "debt_to_equity"],
    "Risk": ["volatility", "from_52w_high", "rsi"],
}

# Composite score weights (normalized 0-100 each, higher = better)
COMPOSITE_WEIGHTS = {
    "return_1y": 0.30,
    "return_6m": 0.10,
    "roe": 0.20,
    "profit_margin": 0.10,
    "pe_ratio": 0.15,      # inverted: lower better
    "debt_to_equity": 0.10, # inverted: lower better
    "volatility": 0.05,     # inverted: lower better
}

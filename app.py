"""Indian Stock Sector Dashboard — Streamlit app.

Flow: pick one or more sectors (Power & Pharma pre-selected) → full ranked stock list →
click a stock to see why it's chosen over its sector peers.
"""
import pandas as pd
import streamlit as st

from analyzer import generate_peer_comparison, generate_rationale, rank_stocks
from data_fetcher import fetch_sector_data
from notes import build_stock_notes
from universe import METRICS, METRIC_GROUPS, SECTORS

st.set_page_config(page_title="India Sector Stock Dashboard", page_icon="📈", layout="wide")

DEFAULT_SECTORS = ["Power & Energy", "Pharmaceuticals & Healthcare"]

st.title("📈 Indian Stock Sector Dashboard")
st.caption("Choose sectors → see every stock ranked → click a stock to see why it's chosen over the others.")


@st.cache_data(ttl=3600, show_spinner=False)
def load_sector(sector: str) -> pd.DataFrame:
    return fetch_sector_data(SECTORS[sector])


# --- Sidebar: sector + metric selection ---
with st.sidebar:
    st.header("⚙️ Controls")

    sectors = st.multiselect(
        "Choose sectors",
        list(SECTORS.keys()),
        default=DEFAULT_SECTORS,
        help="Power & Energy and Pharma are pre-selected. Add or remove as you like.",
    )

    st.divider()
    st.subheader("Ranking")
    rank_mode = st.radio("Rank by", ["Composite score", "Single metric"], horizontal=True)

    sort_metric = "composite_score"
    if rank_mode == "Single metric":
        group = st.selectbox("Metric group", list(METRIC_GROUPS.keys()))
        sort_metric = st.selectbox("Metric", METRIC_GROUPS[group], format_func=lambda k: METRICS[k][0])

    st.divider()
    st.subheader("Display metrics")
    show_metrics = st.multiselect(
        "Columns to show",
        list(METRICS.keys()),
        default=["return_1y", "pe_ratio", "roe", "from_52w_high"],
        format_func=lambda k: METRICS[k][0],
    )

    st.divider()
    st.caption("Data: Yahoo Finance (.NS). Educational use only — not investment advice.")

# --- Main panel ---
if not sectors:
    st.info("👈 Choose at least one sector from the sidebar to get started.")
    st.stop()

# Load and combine selected sectors
frames = []
sector_of = {}
with st.spinner("Fetching stock data… (first load ~5-10s per sector, then cached for 6h)"):
    for sec in sectors:
        df_sec = load_sector(sec)
        if not df_sec.empty:
            frames.append(df_sec)
            for t in df_sec["ticker"]:
                sector_of[t] = sec

if not frames:
    st.error("Could not fetch data for the selected sectors. Check your internet connection and try again.")
    st.stop()

df_all = pd.concat(frames, ignore_index=True)
df_all["sector"] = df_all["ticker"].map(sector_of)

# Rank within each sector, then combine (rank is per-sector so peers are comparable)
ranked = pd.concat(
    [rank_stocks(g, sort_by=sort_metric, top_n=len(g)) for _, g in df_all.groupby("sector")],
    ignore_index=True,
).sort_values("composite_score", ascending=False, na_position="last").reset_index(drop=True)

# --- Sector performance summary (uses scored `ranked` frame) ---
st.subheader("Sector performance")
sec_perf = ranked.groupby("sector").agg(
    stocks=("ticker", "count"),
    avg_1y=("return_1y", "mean"),
    best_1y=("return_1y", "max"),
    avg_score=("composite_score", "mean"),
).reset_index()
# Best stock name per sector
best_names = ranked.loc[ranked.groupby("sector")["return_1y"].idxmax(), ["sector", "name"]]
sec_perf = sec_perf.merge(best_names, on="sector", how="left").rename(columns={"name": "best_stock"})
sec_perf["avg_1y"] = sec_perf["avg_1y"].round(1)
sec_perf["best_1y"] = sec_perf["best_1y"].round(1)
sec_perf["avg_score"] = sec_perf["avg_score"].round(0).astype(int)
sec_perf = sec_perf.sort_values("avg_1y", ascending=False)
sec_perf.columns = ["Sector", "Stocks", "Avg 1Y Return (%)", "Best 1Y (%)", "Best Stock", "Avg Score"]
st.dataframe(
    sec_perf.set_index("Sector"),
    use_container_width=True,
    height=40 + 35 * len(sec_perf),
)

st.divider()

# --- Full ranked table (clickable) ---
st.subheader(f"Ranked stocks — {', '.join(sectors)}")
st.caption(
    f"Ranked by {'composite score' if sort_metric == 'composite_score' else METRICS[sort_metric][0]} · "
    f"{len(ranked)} stocks across {len(sectors)} sector(s) · 👉 **click a row** to see why it's chosen"
)

display_cols = ["name", "sector", "last_price"] + [m for m in show_metrics if m in ranked.columns] + ["composite_score"]
table = ranked[display_cols].copy()
table.columns = (["Stock", "Sector", "Price (₹)"] + [METRICS[m][0] for m in show_metrics if m in ranked.columns] + ["Score"])
table.insert(0, "#", range(1, len(table) + 1))
table.index = [t.replace(".NS", "") for t in ranked["ticker"]]
for c in table.columns:
    if c not in ("Stock", "Sector"):
        table[c] = pd.to_numeric(table[c], errors="coerce").round(2)

selection = st.dataframe(
    table,
    use_container_width=True,
    height=min(60 + 35 * len(table), 520),
    on_select="rerun",
    selection_mode="single-row",
    key="stock_table",
)

# --- Expandable notes for EVERY stock in the ranked list ---
st.subheader("📝 Stock notes")
st.caption("Expand any stock for fundamentals, moat, risks and verdict — no need to select it first.")
for _, srow in ranked.iterrows():
    snote = build_stock_notes(srow, ranked[ranked["sector"] == srow["sector"]])
    score_v = srow.get("composite_score")
    score_txt = f"{score_v:.0f}" if score_v is not None and not pd.isna(score_v) else "–"
    with st.expander(f"**{srow['name']}** · {srow['ticker'].replace('.NS', '')} · Score {score_txt}/100"):
        st.markdown(f"**Verdict:** {snote['verdict']}")
        st.markdown("**Fundamentals**")
        for f in snote["fundamentals"]:
            st.markdown(f"- {f}")
        st.markdown("**Moat**")
        for m in snote["moat"]:
            st.markdown(f"- {m}")
        st.markdown("**Risk flags**")
        for r in snote["risks"]:
            st.markdown(f"- {r}")
        news = srow.get("news")
        if isinstance(news, list) and news:
            st.markdown("**Recent news**")
            for n in news[:3]:
                link = n.get("link")
                title = n.get("title", "")
                st.markdown(f"- [{title}]({link})" if link else f"- {title}")

# --- Drill-down: why this stock over others ---
selected_rows = selection.get("selection", {}).get("rows", [])
if selected_rows:
    idx = selected_rows[0]
    row = ranked.iloc[idx]
    ticker = row["ticker"]
    sector_peers = ranked[ranked["sector"] == row["sector"]]
    rank_in_sector = int((sector_peers["composite_score"] > row["composite_score"]).sum()) + 1
    notes = build_stock_notes(row, sector_peers)

    st.divider()
    with st.container(border=True):
        head_l, head_r = st.columns([3, 2])
        with head_l:
            st.markdown(
                f"## 🎯 {row['name']}  \n"
                f"`{ticker.replace('.NS', '')}` · {row['sector']} · ₹{row['last_price']:.2f} · "
                f"**#{rank_in_sector}** in sector · Score **{row['composite_score']:.0f}/100**"
            )
        with head_r:
            st.metric("Sector rank", f"#{rank_in_sector} / {len(sector_peers)}",
                      delta=f"Top {max(1, round(100 * rank_in_sector / len(sector_peers)))}% of sector")

        st.markdown("#### Why this stock over the others?")
        for pt in generate_peer_comparison(row, sector_peers):
            st.markdown(f"- {pt}")

        st.markdown("#### Key metrics")
        kcols = st.columns(6)
        def _v(key, fmt):
            val = row.get(key)
            return fmt.format(x=val) if val is not None and pd.notna(val) else "n/a"
        kpi = [
            ("1Y Return", _v("return_1y", "{x:.1f}%")),
            ("Revenue YoY", _v("revenue_yoy", "{x:.1f}%")),
            ("Earnings YoY", _v("earnings_yoy", "{x:.1f}%")),
            ("Op. Margin", _v("operating_margin", "{x:.1f}%")),
            ("Debt % of MCap", _v("debt_pct_mcap", "{x:.0f}%")),
            ("P/E", _v("pe_ratio", "{x:.1f}")),
        ]
        for c, (label, val) in zip(kcols, kpi):
            c.metric(label, val)

        # --- Moat ---
        st.markdown("#### 🏰 Moat & competitive advantage")
        for m in notes["moat"]:
            st.markdown(f"- {m}")

        # --- News ---
        st.markdown("#### 📰 Recent company news")
        news = row.get("news")
        if isinstance(news, list) and news:
            for n in news[:5]:
                title = n.get("title", "")
                link = n.get("link")
                if link:
                    st.markdown(f"- [{title}]({link})")
                else:
                    st.markdown(f"- {title}")
        else:
            st.caption("No recent headlines available for this stock.")

        # --- Expandable detailed notes ---
        with st.expander("📋 Full research notes (fundamentals, risks, verdict)", expanded=False):
            st.markdown("**Fundamentals**")
            for f in notes["fundamentals"]:
                st.markdown(f"- {f}")
            st.markdown("**Risk flags**")
            for r in notes["risks"]:
                st.markdown(f"- {r}")
            st.markdown(f"**Verdict:** {notes['verdict']}")

        with st.expander("General investment case (independent of peers)"):
            for r in generate_rationale(row):
                st.markdown(f"- {r}")

        # Peer comparison table
        with st.expander("Compare against sector peers"):
            peer_cols = ["name", "last_price", "return_1y", "pe_ratio", "roe", "debt_to_equity", "composite_score"]
            pt = sector_peers[peer_cols].copy()
            pt.columns = ["Stock", "Price (₹)", "1Y Return (%)", "P/E", "ROE (%)", "D/E", "Score"]
            pt.index = [t.replace(".NS", "") for t in sector_peers["ticker"]]
            for c in pt.columns:
                if c != "Stock":
                    pt[c] = pd.to_numeric(pt[c], errors="coerce").round(2)
            st.dataframe(pt, use_container_width=True)
else:
    st.info("👆 Click any stock in the table above to see why it's chosen over its peers.")

st.divider()
st.caption("⚠️ Disclaimer: This dashboard is for educational purposes only and does not constitute investment advice.")

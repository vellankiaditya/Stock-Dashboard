"""Indian Stock Sector Dashboard — Streamlit app.

Flow: pick one or more sectors (Power & Pharma pre-selected) → full ranked stock list →
click a stock to see why it's chosen over its sector peers. Charts tab shows graphics
for the current selection.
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
sec_perf = ranked.groupby("sector").agg(
    stocks=("ticker", "count"),
    avg_1y=("return_1y", "mean"),
    best_1y=("return_1y", "max"),
    avg_score=("composite_score", "mean"),
).reset_index()
best_names = ranked.loc[ranked.groupby("sector")["return_1y"].idxmax(), ["sector", "name"]]
sec_perf = sec_perf.merge(best_names, on="sector", how="left").rename(columns={"name": "best_stock"})
sec_perf["avg_1y"] = sec_perf["avg_1y"].round(1)
sec_perf["best_1y"] = sec_perf["best_1y"].round(1)
sec_perf["avg_score"] = sec_perf["avg_score"].round(0).astype(int)
sec_perf = sec_perf.sort_values("avg_1y", ascending=False)
sec_perf.columns = ["Sector", "Stocks", "Avg 1Y Return (%)", "Best 1Y (%)", "Best Stock", "Avg Score"]

# --- Full ranked table (clickable) ---
display_cols = ["name", "sector", "last_price"] + [m for m in show_metrics if m in ranked.columns] + ["composite_score"]
table = ranked[display_cols].copy()
table.columns = (["Stock", "Sector", "Price (₹)"] + [METRICS[m][0] for m in show_metrics if m in ranked.columns] + ["Score"])
table.insert(0, "#", range(1, len(table) + 1))
table.index = [t.replace(".NS", "") for t in ranked["ticker"]]
for c in table.columns:
    if c not in ("Stock", "Sector"):
        table[c] = pd.to_numeric(table[c], errors="coerce").round(2)

tab_table, tab_charts = st.tabs(["📋 Table & Notes", "📊 Charts"])

# ==================== TAB 1: TABLE & NOTES ====================
with tab_table:
    st.subheader("Sector performance")
    st.dataframe(
        sec_perf.set_index("Sector"),
        use_container_width=True,
        height=40 + 35 * len(sec_perf),
    )

    st.divider()
    st.subheader(f"Ranked stocks — {', '.join(sectors)}")
    st.caption(
        f"Ranked by {'composite score' if sort_metric == 'composite_score' else METRICS[sort_metric][0]} · "
        f"{len(ranked)} stocks across {len(sectors)} sector(s) · 👉 **click a row** to see why it's chosen"
    )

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

            st.markdown("#### 🏰 Moat & competitive advantage")
            for m in notes["moat"]:
                st.markdown(f"- {m}")

            st.markdown("#### 📰 Recent company news")
            news = row.get("news")
            if isinstance(news, list) and news:
                for n in news[:5]:
                    title = n.get("title", "")
                    link = n.get("link")
                    st.markdown(f"- [{title}]({link})" if link else f"- {title}")
            else:
                st.caption("No recent headlines available for this stock.")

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

# ==================== TAB 2: CHARTS ====================
with tab_charts:
    import plotly.express as px
    import plotly.graph_objects as go

    st.subheader(f"Charts — {', '.join(sectors)}")
    st.caption(f"Visualizing {len(ranked)} stocks across {len(sectors)} sector(s), ranked by "
               f"{'composite score' if sort_metric == 'composite_score' else METRICS[sort_metric][0]}")

    chart_df = ranked.copy()
    chart_df["label"] = chart_df["ticker"].str.replace(".NS", "", regex=False)

    # --- Chart controls ---
    c1, c2 = st.columns(2)
    with c1:
        scatter_y = st.selectbox(
            "Scatter: Y-axis metric",
            ["return_1y", "pe_ratio", "roe", "revenue_yoy", "earnings_yoy", "operating_margin", "debt_pct_mcap", "composite_score"],
            index=0,
            format_func=lambda k: METRICS.get(k, (k, None, True))[0],
        )
    with c2:
        scatter_x = st.selectbox(
            "Scatter: X-axis metric",
            ["pe_ratio", "roe", "return_1y", "revenue_yoy", "earnings_yoy", "operating_margin", "debt_pct_mcap", "composite_score"],
            index=0,
            format_func=lambda k: METRICS.get(k, (k, None, True))[0],
        )

    # --- Scatter: valuation vs performance, sized by score, colored by sector ---
    st.markdown("##### Valuation vs Performance (bubble size = composite score)")
    fig = px.scatter(
        chart_df.dropna(subset=[scatter_x, scatter_y]),
        x=scatter_x, y=scatter_y,
        size="composite_score", color="sector",
        hover_name="name",
        text="label",
        labels={scatter_x: METRICS.get(scatter_x, (scatter_x,))[0],
                scatter_y: METRICS.get(scatter_y, (scatter_y,))[0]},
        height=480,
    )
    fig.update_traces(textposition="top center", textfont_size=9)
    fig.update_layout(margin=dict(l=20, r=20, t=30, b=20), legend_title="Sector")
    st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # --- Bar: composite score ranking ---
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("##### Composite score by stock")
        fig_bar = px.bar(
            chart_df.sort_values("composite_score", ascending=True),
            x="composite_score", y="label", color="sector", orientation="h",
            hover_name="name", height=max(360, 26 * len(chart_df)),
            labels={"composite_score": "Score (0-100)", "label": ""},
        )
        fig_bar.update_layout(margin=dict(l=20, r=20, t=30, b=20), showlegend=False)
        st.plotly_chart(fig_bar, use_container_width=True)

    with col_b:
        st.markdown("##### 1Y return by stock")
        fig_ret = px.bar(
            chart_df.sort_values("return_1y", ascending=True),
            x="return_1y", y="label", color="sector", orientation="h",
            hover_name="name", height=max(360, 26 * len(chart_df)),
            labels={"return_1y": "1Y Return (%)", "label": ""},
        )
        fig_ret.update_layout(margin=dict(l=20, r=20, t=30, b=20), showlegend=False)
        st.plotly_chart(fig_ret, use_container_width=True)

    st.divider()

    # --- Sector-level charts ---
    col_c, col_d = st.columns(2)
    with col_c:
        st.markdown("##### Sector avg 1Y return")
        fig_sec = px.bar(
            sec_perf, x="Sector", y="Avg 1Y Return (%)", color="Sector",
            hover_name="Best Stock", text="Avg 1Y Return (%)", height=380,
        )
        fig_sec.update_layout(margin=dict(l=20, r=20, t=30, b=20), showlegend=False)
        st.plotly_chart(fig_sec, use_container_width=True)

    with col_d:
        st.markdown("##### Sector avg composite score")
        fig_score = px.bar(
            sec_perf, x="Sector", y="Avg Score", color="Sector",
            text="Avg Score", height=380,
        )
        fig_score.update_layout(margin=dict(l=20, r=20, t=30, b=20), showlegend=False)
        st.plotly_chart(fig_score, use_container_width=True)

    st.divider()

    # --- Radar: top 3 stocks per sector across key dimensions ---
    st.markdown("##### Top-3 stocks per sector — quality radar")
    radar_dims = ["return_1y", "roe", "profit_margin", "pe_ratio", "debt_to_equity"]
    radar_labels = ["1Y Return", "ROE", "Profit Margin", "P/E (inv.)", "Low Debt"]
    top_per_sector = (
        chart_df.sort_values("composite_score", ascending=False)
        .groupby("sector").head(3)
    )
    # Normalize each dim 0-1 across the selection (invert P/E and D/E so bigger = better)
    norm = {}
    for dim in radar_dims:
        col = top_per_sector[dim].astype(float)
        invert = dim in ("pe_ratio", "debt_to_equity")
        rng = (col.max() - col.min()) or 1
        n = (col - col.min()) / rng
        norm[dim] = (1 - n) if invert else n
    fig_radar = go.Figure()
    for _, r in top_per_sector.iterrows():
        vals = [norm[d].loc[r.name] * 100 for d in radar_dims]
        fig_radar.add_trace(go.Scatterpolar(
            r=vals + [vals[0]],
            theta=radar_labels + [radar_labels[0]],
            fill="toself", opacity=0.25,
            name=r["label"],
        ))
    fig_radar.update_layout(
        polar=dict(radialaxis=dict(range=[0, 100], showticklabels=False)),
        showlegend=True, height=460,
        margin=dict(l=40, r=40, t=30, b=40),
    )
    st.plotly_chart(fig_radar, use_container_width=True)

st.divider()
st.caption("⚠️ Disclaimer: This dashboard is for educational purposes only and does not constitute investment advice.")

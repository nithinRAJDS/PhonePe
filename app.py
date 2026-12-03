"""
PhonePe Pulse — Streamlit analytics app.

A replica of the PhonePe app experience: signature purple on white, rounded
cards, six pages with Previous/Next navigation, an interactive India map,
Indian-system currency everywhere, global filters, a free-text question box
and a data explorer.

Run:  streamlit run app.py
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import fmt
import nl2sql
import theme

DB = Path("phonepe.db")
GEO = Path("assets/india_states.geojson")

st.set_page_config(page_title="PhonePe Pulse Analytics", page_icon="💜",
                   layout="wide", initial_sidebar_state="expanded")

theme.register_template()
st.markdown(theme.CSS, unsafe_allow_html=True)


# --------------------------------------------------------------------------
# Data access
# --------------------------------------------------------------------------
@st.cache_resource
def ensure_db() -> bool:
    if not DB.exists():
        import build_db
        build_db.build()
    return True


@st.cache_data(show_spinner=False)
def q(sql: str, params: tuple = ()) -> pd.DataFrame:
    con = sqlite3.connect(DB)
    try:
        return pd.read_sql_query(sql, con, params=params)
    finally:
        con.close()


@st.cache_data(show_spinner=False)
def load_geo() -> dict:
    return json.loads(GEO.read_text())


ensure_db()

# --------------------------------------------------------------------------
# Session state
# --------------------------------------------------------------------------
PAGES = ["Overview", "Transactions", "Users", "India Map", "Top Performers", "Insights"]
if "page" not in st.session_state:
    st.session_state.page = 0
if "qa_idx" not in st.session_state:
    st.session_state.qa_idx = 0
if "history" not in st.session_state:
    st.session_state.history = []


def goto(i: int):
    st.session_state.page = max(0, min(len(PAGES) - 1, i))


# --------------------------------------------------------------------------
# Sidebar: navigation + filters
# --------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        '<div style="display:flex;align-items:center;gap:12px;margin-bottom:18px;">'
        '<div style="width:44px;height:44px;border-radius:12px;background:#fff;display:flex;'
        'align-items:center;justify-content:center;font-weight:800;font-size:21px;color:#5F259F;">पे</div>'
        '<div><div style="font-size:16px;font-weight:800;color:#fff;line-height:1.1;">PhonePe Pulse</div>'
        '<div style="font-size:11px;color:rgba(255,255,255,.7);">India payments analytics</div></div></div>',
        unsafe_allow_html=True)

    st.markdown("##### Navigate")
    sel = st.radio("Page", PAGES, index=st.session_state.page,
                   label_visibility="collapsed", key="nav_radio")
    if PAGES.index(sel) != st.session_state.page:
        st.session_state.page = PAGES.index(sel)
        st.rerun()

    st.markdown("---")
    st.markdown("##### Filters")

    years = q("SELECT DISTINCT year FROM agg_transaction ORDER BY year")["year"].tolist()
    f_year = st.multiselect("Year", years, default=[], placeholder="All years")
    f_quarter = st.multiselect("Quarter", [1, 2, 3, 4], default=[], placeholder="All quarters")

    states = q("SELECT DISTINCT state_label FROM agg_transaction ORDER BY state_label")["state_label"].tolist()
    f_state = st.multiselect("State", states, default=[], placeholder="All states")

    ttypes = q("SELECT DISTINCT trans_type FROM agg_transaction ORDER BY trans_type")["trans_type"].tolist()
    f_type = st.multiselect("Transaction type", ttypes, default=[], placeholder="All types")

    brands = q("SELECT DISTINCT brand FROM agg_user ORDER BY brand")["brand"].tolist()
    f_brand = st.multiselect("Device brand", brands, default=[], placeholder="All brands")

    if st.button("↺ Reset filters", use_container_width=True):
        for k in ("f_year", "f_quarter", "f_state", "f_type", "f_brand"):
            st.session_state.pop(k, None)
        st.rerun()

    st.markdown("---")
    st.caption("Data: PhonePe Pulse · 2018 Q1 – 2022 Q4")


# --------------------------------------------------------------------------
# Filter helpers
# --------------------------------------------------------------------------
def where_clause(alias: str = "", use_type: bool = True, use_brand: bool = False):
    """Build a WHERE fragment + params from the active sidebar filters."""
    a = f"{alias}." if alias else ""
    parts, params = [], []
    if f_year:
        parts.append(f"{a}year IN ({','.join('?' * len(f_year))})")
        params += f_year
    if f_quarter:
        parts.append(f"{a}quarter IN ({','.join('?' * len(f_quarter))})")
        params += f_quarter
    if f_state:
        parts.append(f"{a}state_label IN ({','.join('?' * len(f_state))})")
        params += f_state
    if use_type and f_type:
        parts.append(f"{a}trans_type IN ({','.join('?' * len(f_type))})")
        params += f_type
    if use_brand and f_brand:
        parts.append(f"{a}brand IN ({','.join('?' * len(f_brand))})")
        params += f_brand
    return (" WHERE " + " AND ".join(parts) if parts else ""), tuple(params)


def active_chips() -> list[str]:
    out = []
    if f_year:
        out.append("Year: " + ", ".join(map(str, f_year)))
    if f_quarter:
        out.append("Quarter: " + ", ".join(f"Q{x}" for x in f_quarter))
    if f_state:
        out.append("State: " + (", ".join(f_state) if len(f_state) <= 2 else f"{len(f_state)} selected"))
    if f_type:
        out.append("Type: " + (", ".join(f_type) if len(f_type) <= 2 else f"{len(f_type)} selected"))
    if f_brand:
        out.append("Brand: " + (", ".join(f_brand) if len(f_brand) <= 2 else f"{len(f_brand)} selected"))
    return out


def row_count() -> int:
    w, p = where_clause()
    return int(q(f"SELECT COUNT(*) c FROM agg_transaction{w}", p)["c"].iloc[0])


# --------------------------------------------------------------------------
# Chart helpers
# --------------------------------------------------------------------------
def style(fig, height=380, title=None):
    fig.update_layout(height=height, title=title, showlegend=fig.layout.showlegend)
    return fig


def bar(df, x, y, title, color=theme.PURPLE, horizontal=False, currency=True, height=380):
    d = df.copy()
    if currency:
        div, suf = fmt.axis_currency(d[y])
        d[y] = d[y] / div
        lab = suf.strip()
    else:
        div, suf = fmt.axis_count(d[y])
        d[y] = d[y] / div
        lab = suf.strip()
    if horizontal:
        fig = px.bar(d, x=y, y=x, orientation="h", title=title,
                     color_discrete_sequence=[color], text_auto=".2s")
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.update_xaxes(title=f"{'₹' if currency else ''}{lab}")
        fig.update_yaxes(title="", autorange="reversed")
    else:
        fig = px.bar(d, x=x, y=y, title=title, color_discrete_sequence=[color], text_auto=".2s")
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.update_yaxes(title=f"{'₹' if currency else ''}{lab}")
        fig.update_xaxes(title="")
    return style(fig, height)


def line(df, x, y, title, currency=True, height=380):
    d = df.copy()
    if currency:
        div, suf = fmt.axis_currency(d[y])
    else:
        div, suf = fmt.axis_count(d[y])
    d[y] = d[y] / div
    fig = px.line(d, x=x, y=y, title=title, markers=True,
                  color_discrete_sequence=[theme.PURPLE])
    fig.update_traces(line=dict(width=3), marker=dict(size=7, line=dict(width=2, color="white")))
    fig.update_yaxes(title=f"{'₹' if currency else ''}{suf.strip()}")
    fig.update_xaxes(title="")
    return style(fig, height)


def donut(df, names, values, title, height=380):
    fig = px.pie(df, names=names, values=values, title=title, hole=0.55,
                 color_discrete_sequence=theme.PALETTE)
    fig.update_traces(textposition="inside", textinfo="percent",
                      textfont=dict(size=12, color="white"),
                      marker=dict(line=dict(color="white", width=2)))
    fig.update_layout(legend=dict(orientation="v", x=1.02, y=0.5))
    return style(fig, height)


# --------------------------------------------------------------------------
# Page 1 — Overview
# --------------------------------------------------------------------------
def page_overview():
    w, p = where_clause()
    tot = q(f"SELECT SUM(amount) amt, SUM(trans_count) cnt FROM agg_transaction{w}", p).iloc[0]
    users = q(f"SELECT SUM(user_count) u FROM map_user{where_clause(use_type=False)[0]}",
              where_clause(use_type=False)[1]).iloc[0]["u"]
    n_states = q(f"SELECT COUNT(DISTINCT state) c FROM agg_transaction{w}", p)["c"].iloc[0]
    ticket = tot["amt"] / tot["cnt"] if tot["cnt"] else 0

    st.markdown(theme.kpi_grid([
        theme.kpi("Total transaction value", fmt.inr(tot["amt"]), "across all quarters", "💰"),
        theme.kpi("Total transactions", fmt.count(tot["cnt"]), "payment events", "🔄"),
        theme.kpi("Registered users", fmt.count(users), "map_user, all quarters", "👥"),
        theme.kpi("Average ticket", fmt.inr(ticket), "per transaction", "🎫"),
        theme.kpi("States & UTs", f"{int(n_states)}", "covered", "🗺️"),
    ]), unsafe_allow_html=True)

    st.markdown(theme.section("Transaction value over time", "quarterly, all states"), unsafe_allow_html=True)
    ts = q(f"SELECT period, SUM(amount) amt, SUM(trans_count) cnt FROM agg_transaction{w} "
           f"GROUP BY period ORDER BY period", p)
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(line(ts, "period", "amt", "Transaction value (₹)"), use_container_width=True)
    with c2:
        st.plotly_chart(line(ts, "period", "cnt", "Transaction volume", currency=False),
                        use_container_width=True)
    st.markdown(theme.insight(
        f"Value grew <b>{ts['amt'].iloc[-1] / ts['amt'].iloc[0]:.0f}×</b> from "
        f"{ts['period'].iloc[0]} to {ts['period'].iloc[-1]} — growth is compounding every quarter."),
        unsafe_allow_html=True)

    st.markdown(theme.section("Transaction-type mix", "share of value"), unsafe_allow_html=True)
    mix = q(f"SELECT trans_type, SUM(amount) amt FROM agg_transaction{w} GROUP BY trans_type "
            f"ORDER BY amt DESC", p)
    c1, c2 = st.columns([1, 1])
    with c1:
        st.plotly_chart(donut(mix, "trans_type", "amt", "Share of transaction value"),
                        use_container_width=True)
    with c2:
        st.plotly_chart(bar(mix, "trans_type", "amt", "Value by transaction type", horizontal=True),
                        use_container_width=True)
    top = mix.iloc[0]
    st.markdown(theme.insight(
        f"<b>{top['trans_type']}</b> dominates with <b>{top['amt'] / mix['amt'].sum() * 100:.1f}%</b> "
        f"of all value — PhonePe is still primarily a person-to-person rail."), unsafe_allow_html=True)


# --------------------------------------------------------------------------
# Page 2 — Transactions
# --------------------------------------------------------------------------
def page_transactions():
    w, p = where_clause()
    st.markdown(theme.section("Transaction performance", "volume, value and ticket size"),
                unsafe_allow_html=True)

    ts = q(f"SELECT period, SUM(amount) amt, SUM(trans_count) cnt FROM agg_transaction{w} "
           f"GROUP BY period ORDER BY period", p)
    ts["ticket"] = ts["amt"] / ts["cnt"]
    st.plotly_chart(line(ts, "period", "ticket", "Average ticket size (₹)"), use_container_width=True)
    st.markdown(theme.insight(
        f"Ticket size is stable at <b>{fmt.inr(ts['ticket'].mean())}</b> on average — growth comes from "
        f"<b>more</b> transactions, not bigger ones."), unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(theme.section("By transaction type"), unsafe_allow_html=True)
        tt = q(f"SELECT trans_type, SUM(amount) amt, SUM(trans_count) cnt FROM agg_transaction{w} "
               f"GROUP BY trans_type ORDER BY amt DESC", p)
        tt["ticket"] = tt["amt"] / tt["cnt"]
        st.plotly_chart(bar(tt, "trans_type", "amt", "Value by type", horizontal=True),
                        use_container_width=True)
    with c2:
        st.markdown(theme.section("Ticket size by type"), unsafe_allow_html=True)
        st.plotly_chart(bar(tt, "trans_type", "ticket", "Average ticket (₹)", color=theme.CYAN,
                            horizontal=True), use_container_width=True)

    st.markdown(theme.section("State × quarter heatmap", "top 12 states by value"),
                unsafe_allow_html=True)
    hm = q(f"SELECT state_label, period, SUM(amount) amt FROM agg_transaction{w} "
           f"GROUP BY state_label, period", p)
    top_states = (hm.groupby("state_label")["amt"].sum().nlargest(12).index.tolist())
    hp = hm[hm.state_label.isin(top_states)].pivot_table(
        index="state_label", columns="period", values="amt", aggfunc="sum").reindex(top_states)
    fig = px.imshow(hp / 1e7, aspect="auto", color_continuous_scale="Purples",
                    labels=dict(color="₹ Cr"), title="Transaction value by state and quarter (₹ Cr)")
    fig.update_layout(height=440)
    st.plotly_chart(fig, use_container_width=True)


# --------------------------------------------------------------------------
# Page 3 — Users
# --------------------------------------------------------------------------
def page_users():
    wu, pu = where_clause(use_type=False, use_brand=True)
    st.markdown(theme.section("User growth", "registered users, all 20 quarters"), unsafe_allow_html=True)
    ut = q(f"SELECT period, SUM(user_count) u FROM map_user{where_clause(use_type=False)[0]} "
           f"GROUP BY period ORDER BY period", where_clause(use_type=False)[1])
    st.plotly_chart(line(ut, "period", "u", "Registered users", currency=False), use_container_width=True)
    st.markdown(theme.insight(
        f"Registered users grew <b>{ut['u'].iloc[-1] / ut['u'].iloc[0]:.1f}×</b> from "
        f"{ut['period'].iloc[0]} to {ut['period'].iloc[-1]}."), unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(theme.section("Device brands"), unsafe_allow_html=True)
        br = q(f"SELECT brand, SUM(user_count) u FROM agg_user{wu} GROUP BY brand ORDER BY u DESC LIMIT 10", pu)
        st.plotly_chart(bar(br, "brand", "u", "Top 10 brands by users", currency=False, horizontal=True),
                        use_container_width=True)
    with c2:
        st.markdown(theme.section("Brand share"), unsafe_allow_html=True)
        st.plotly_chart(donut(br, "brand", "u", "Brand share of users"), use_container_width=True)
    st.markdown(theme.insight(
        f"<b>{br['brand'].iloc[0]}</b> leads with <b>{br['u'].iloc[0] / br['u'].sum() * 100:.1f}%</b> "
        f"of users — an Android-first, value-phone user base."), unsafe_allow_html=True)

    st.markdown(theme.section("Engagement: transactions per user", "latest quarter, by state"),
                unsafe_allow_html=True)
    eng = q("""
        SELECT t.state_label,
               SUM(t.trans_count) * 1.0 / NULLIF(SUM(u.user_count), 0) AS txn_per_user
        FROM map_transaction t
        JOIN map_user u ON t.state = u.state AND t.district = u.district
                       AND t.year = u.year AND t.quarter = u.quarter
        WHERE t.year = (SELECT MAX(year) FROM map_transaction)
        GROUP BY t.state_label ORDER BY txn_per_user DESC LIMIT 12
    """)
    st.plotly_chart(bar(eng, "state_label", "txn_per_user", "Transactions per registered user",
                        color=theme.CYAN, horizontal=True, currency=False), use_container_width=True)


# --------------------------------------------------------------------------
# Page 4 — India Map
# --------------------------------------------------------------------------
def page_map():
    st.markdown(theme.section("India map", "transaction value or volume by state"),
                unsafe_allow_html=True)
    metric = st.radio("Show", ["Transaction value", "Transaction volume"], horizontal=True,
                      label_visibility="collapsed")
    col = "amount" if metric == "Transaction value" else "trans_count"
    w, p = where_clause()
    sm = q(f"SELECT state, state_label, SUM({col}) v FROM agg_transaction{w} GROUP BY state, state_label", p)

    geo = load_geo()
    fig = px.choropleth(
        sm, geojson=geo, locations="state", featureidkey="properties.state",
        color="v", hover_name="state_label",
        hover_data={"v": ":,.0f", "state": False},
        color_continuous_scale=["#F5F0FA", "#DDD6FE", "#A78BFA", "#7C3AED", "#5F259F", "#3D1766"],
        labels={"v": metric},
    )
    fig.update_geos(fitbounds="locations", visible=False, bgcolor="rgba(0,0,0,0)")
    fig.update_layout(height=560, margin=dict(l=0, r=0, t=10, b=0),
                      coloraxis_colorbar=dict(title=metric, thickness=14, len=0.6))
    st.plotly_chart(fig, use_container_width=True)

    top = sm.nlargest(1, "v").iloc[0]
    st.markdown(theme.insight(
        f"<b>{top['state_label']}</b> leads on {metric.lower()} at "
        f"<b>{fmt.inr(top['v']) if col == 'amount' else fmt.count(top['v'])}</b>."),
        unsafe_allow_html=True)

    st.markdown(theme.section("District drill-down", "pick a state to rank its districts"),
                unsafe_allow_html=True)
    states = q("SELECT DISTINCT state_label FROM map_transaction ORDER BY state_label")["state_label"].tolist()
    pick = st.selectbox("State", states, index=states.index("Karnataka") if "Karnataka" in states else 0)
    dm = q("SELECT district, SUM(amount) amt, SUM(trans_count) cnt FROM map_transaction "
           "WHERE state_label = ? GROUP BY district ORDER BY amt DESC LIMIT 15", (pick,))
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(bar(dm, "district", "amt", f"Top districts in {pick} (₹)", horizontal=True),
                        use_container_width=True)
    with c2:
        fig = px.treemap(dm, path=["district"], values="amt", title=f"District contribution — {pick}",
                         color="amt", color_continuous_scale="Purples")
        fig.update_layout(height=380)
        st.plotly_chart(fig, use_container_width=True)


# --------------------------------------------------------------------------
# Page 5 — Top Performers
# --------------------------------------------------------------------------
def page_top():
    w, p = where_clause()
    st.markdown(theme.section("Top performers", "states, districts and brands"), unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        stt = q(f"SELECT state_label, SUM(amount) amt FROM agg_transaction{w} "
                f"GROUP BY state_label ORDER BY amt DESC LIMIT 10", p)
        st.plotly_chart(bar(stt, "state_label", "amt", "Top 10 states by value", horizontal=True),
                        use_container_width=True)
    with c2:
        dst = q(f"SELECT district, state_label, SUM(amount) amt FROM map_transaction{w} "
                f"GROUP BY district, state_label ORDER BY amt DESC LIMIT 10", p)
        dst["label"] = dst["district"].str.title() + " · " + dst["state_label"]
        st.plotly_chart(bar(dst, "label", "amt", "Top 10 districts by value", color=theme.CYAN,
                            horizontal=True), use_container_width=True)

    st.markdown(theme.section("Top districts table", "with volume and ticket size"),
                unsafe_allow_html=True)
    tbl = q(f"SELECT district, state_label, SUM(amount) amt, SUM(trans_count) cnt "
            f"FROM map_transaction{w} GROUP BY district, state_label ORDER BY amt DESC LIMIT 25", p)
    tbl["ticket"] = tbl["amt"] / tbl["cnt"]
    show = tbl.copy()
    show["amt"] = show["amt"].map(fmt.inr)
    show["cnt"] = show["cnt"].map(fmt.count)
    show["ticket"] = show["ticket"].map(fmt.inr)
    show.columns = ["District", "State", "Value", "Transactions", "Ticket size"]
    st.dataframe(show, use_container_width=True, hide_index=True, height=420)
    st.download_button("⬇ Download CSV", tbl.to_csv(index=False).encode(),
                       "top_districts.csv", "text/csv")


# --------------------------------------------------------------------------
# Page 6 — Insights (question box + explorer)
# --------------------------------------------------------------------------
def page_insights():
    st.markdown(theme.section("Ask the data", "any question in plain English"),
                unsafe_allow_html=True)

    c1, c2 = st.columns([4, 1])
    with c1:
        question = st.text_input("Question", placeholder="e.g. Which state has the highest transaction value?",
                                 label_visibility="collapsed", key="qbox")
    with c2:
        ask_clicked = st.button("Ask →", use_container_width=True)

    examples = ["Which state has the highest transaction value?",
                "Show the transaction value trend by quarter",
                "Top 5 districts by transaction value",
                "Which brand has the most users?",
                "What is the average ticket size?"]
    st.caption("Try: " + " · ".join(f"*{e}*" for e in examples[:3]))

    if ask_clicked and question.strip():
        ctx = {"last_question": st.session_state.history[-1]["q"]} if st.session_state.history else None
        with st.spinner("Working it out…"):
            ans = nl2sql.ask(question, context=ctx)
        st.session_state.history.append({"q": question, "a": ans})
        st.session_state.history = st.session_state.history[-5:]

    if st.session_state.history:
        ans = st.session_state.history[-1]["a"]
        st.markdown(f'<div class="qa-a">💡 <b>Answer:</b> {ans.sentence}</div>', unsafe_allow_html=True)
        if ans.ok:
            # chart
            df = ans.df
            if ans.chart == "kpi":
                v = df.iloc[0, 0]
                st.markdown(theme.kpi_grid([theme.kpi("Result", fmt.inr(v) if v > 1000 else fmt.count(v),
                                                      ans.question[:40], "🎯")]), unsafe_allow_html=True)
            elif ans.chart == "line":
                st.plotly_chart(line(df, ans.x, ans.y, ans.question[:60]), use_container_width=True)
            elif ans.chart == "bar":
                st.plotly_chart(bar(df, ans.x, ans.y, ans.question[:60], horizontal=len(df) > 6),
                                use_container_width=True)
            st.dataframe(df, use_container_width=True, hide_index=True, height=280)
            st.download_button("⬇ Download CSV", df.to_csv(index=False).encode(),
                               "answer.csv", "text/csv")
            with st.expander("View generated SQL"):
                st.code(ans.sql, language="sql")
        else:
            st.warning("I couldn't map that to the data. Try rephrasing — for example:")
            for s in ans.suggestions:
                st.markdown(f"- {s}")

    st.markdown(theme.section("Data explorer", "search and download any table"), unsafe_allow_html=True)
    table = st.selectbox("Table", ["agg_transaction", "map_transaction", "agg_user", "map_user",
                                   "top_transaction", "top_user"])
    search = st.text_input("Search", placeholder="filter rows by any text…", key="explore_search")
    df = q(f"SELECT * FROM {table} LIMIT 5000")
    if search:
        mask = df.astype(str).apply(lambda r: r.str.contains(search, case=False, na=False)).any(axis=1)
        df = df[mask]
    st.caption(f"{len(df):,} rows")
    st.dataframe(df, use_container_width=True, hide_index=True, height=360)
    st.download_button("⬇ Download CSV", df.to_csv(index=False).encode(), f"{table}.csv", "text/csv")


# --------------------------------------------------------------------------
# Router
# --------------------------------------------------------------------------
PAGE_FUNCS = [page_overview, page_transactions, page_users, page_map, page_top, page_insights]
TITLES = {
    "Overview": ("PhonePe Pulse", "India's digital payments, decoded"),
    "Transactions": ("Transactions", "Volume, value and ticket size"),
    "Users": ("Users", "Growth, engagement and device mix"),
    "India Map": ("India Map", "State and district performance"),
    "Top Performers": ("Top Performers", "Leading states, districts and brands"),
    "Insights": ("Insights", "Ask anything, explore everything"),
}

cur = st.session_state.page
name = PAGES[cur]
title, sub = TITLES[name]

st.markdown(theme.hero(title, sub), unsafe_allow_html=True)
st.markdown(theme.pagebar(cur, len(PAGES), name), unsafe_allow_html=True)
st.markdown(theme.chips(active_chips()), unsafe_allow_html=True)
st.caption(f"Live row count after filters: **{row_count():,}** transaction rows")

PAGE_FUNCS[cur]()

# Previous / Next
st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
c1, c2, c3 = st.columns([1, 2, 1])
with c1:
    if cur > 0 and st.button("← Previous", use_container_width=True):
        goto(cur - 1)
        st.rerun()
with c3:
    if cur < len(PAGES) - 1 and st.button("Next →", use_container_width=True):
        goto(cur + 1)
        st.rerun()

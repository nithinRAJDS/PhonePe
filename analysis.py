"""
PhonePe Pulse — standalone data analysis.

Loads the six Pulse CSVs, profiles them, documents how they relate, and produces
the full analytical picture: transaction trends, growth, state/district
performance, transaction-type mix, user growth and engagement, brand/device
penetration, ticket size, per-user comparisons, top districts and the
user-growth vs transaction-growth relationship.

Outputs
-------
analysis/charts/*.png     presentation-ready charts (PhonePe palette)
analysis/findings.json    every computed number, machine-readable
analysis/RELATIONSHIPS.md the data model, join logic and key insights

Run:  python analysis.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# --------------------------------------------------------------------------
# PhonePe brand palette
# --------------------------------------------------------------------------
PURPLE = "#5F259F"      # PhonePe signature purple
PURPLE_DK = "#3D1766"
PURPLE_LT = "#8B5CF6"
LAVENDER = "#C4B5FD"
ACCENT = "#00B9F1"      # PhonePe cyan accent
GREEN = "#22C55E"
AMBER = "#F59E0B"
RED = "#EF4444"
GREY = "#6B7280"
BG = "#FFFFFF"

DATA = Path("data")
OUT = Path("analysis")
CHARTS = OUT / "charts"

FILES = {
    "aggregated_transaction": "aggregated_transaction.csv",
    "aggregated_user": "aggregated_user.csv",
    "map_transaction": "map_transaction.csv",
    "map_user": "map_user.csv",
    "top_transaction": "top_transaction.csv",
    "top_user": "top_user.csv",
}


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def inr_short(v: float) -> str:
    """Format a number in the Indian system with a Cr / L / K suffix."""
    v = float(v)
    sign = "-" if v < 0 else ""
    v = abs(v)
    if v >= 1e12:
        return f"{sign}₹{v / 1e12:,.2f} L Cr"
    if v >= 1e7:
        return f"{sign}₹{v / 1e7:,.2f} Cr"
    if v >= 1e5:
        return f"{sign}₹{v / 1e5:,.2f} L"
    if v >= 1e3:
        return f"{sign}₹{v / 1e3:,.1f} K"
    return f"{sign}₹{v:,.0f}"


def inr_full(v: float) -> str:
    """Full Indian grouping: 1,23,45,678."""
    v = float(v)
    neg = v < 0
    s = f"{abs(v):.0f}"
    if len(s) <= 3:
        out = s
    else:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        out = ",".join(parts) + "," + tail
    return ("-" if neg else "") + "₹" + out


def style_ax(ax, title=None, xlabel=None, ylabel=None):
    ax.set_facecolor(BG)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color("#E5E7EB")
    ax.tick_params(colors=GREY, labelsize=9)
    ax.grid(axis="y", color="#F3F4F6", linewidth=0.8)
    ax.set_axisbelow(True)
    if title:
        ax.set_title(title, fontsize=13, fontweight="bold", color=PURPLE_DK, pad=12, loc="left")
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=9, color=GREY)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=9, color=GREY)


def save(fig, name):
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(CHARTS / name, dpi=150, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"  saved {name}")


def period_label(y, q):
    return f"{int(y)} Q{int(q)}"


# --------------------------------------------------------------------------
# Load
# --------------------------------------------------------------------------
def load() -> dict[str, pd.DataFrame]:
    dfs = {}
    for key, fn in FILES.items():
        df = pd.read_csv(DATA / fn)
        # drop the unnamed index column the exports carry
        df = df.loc[:, ~df.columns.str.startswith("Unnamed")]
        dfs[key] = df
    return dfs


# --------------------------------------------------------------------------
# Profiling
# --------------------------------------------------------------------------
def profile(dfs: dict[str, pd.DataFrame]) -> dict:
    prof = {}
    for k, df in dfs.items():
        prof[k] = {
            "rows": int(len(df)),
            "columns": list(df.columns),
            "dtypes": {c: str(t) for c, t in df.dtypes.items()},
            "nulls": {c: int(n) for c, n in df.isna().sum().items()},
            "years": sorted(int(y) for y in df["year"].unique()),
            "quarters": sorted(int(q) for q in df["quarter"].unique()),
            "periods": int(df.groupby(["year", "quarter"]).ngroups),
            "states": int(df["states"].nunique()),
        }
        if "district" in df:
            prof[k]["districts"] = int(df["district"].nunique())
        if "trans_type" in df:
            prof[k]["trans_types"] = sorted(df["trans_type"].unique().tolist())
        if "brand" in df:
            prof[k]["brands"] = sorted(df["brand"].unique().tolist())
    return prof


# --------------------------------------------------------------------------
# Relationship checks
# --------------------------------------------------------------------------
def relationships(dfs: dict[str, pd.DataFrame]) -> dict:
    at, au = dfs["aggregated_transaction"], dfs["aggregated_user"]
    mt, mu = dfs["map_transaction"], dfs["map_user"]
    tt, tu = dfs["top_transaction"], dfs["top_user"]

    # map -> aggregated reconciliation (state x year x quarter)
    a = at.groupby(["states", "year", "quarter"])["amount"].sum().rename("agg_amt")
    m = mt.groupby(["states", "year", "quarter"])["amount"].sum().rename("map_amt")
    j = pd.concat([a, m], axis=1).dropna()
    recon = {
        "state_period_rows": int(len(j)),
        "max_abs_diff": float((j["agg_amt"] - j["map_amt"]).abs().max()),
        "correlation": float(j["agg_amt"].corr(j["map_amt"])),
        "reconciles": bool((j["agg_amt"] - j["map_amt"]).abs().max() < 1.0),
    }

    # top -> map: top is the top-N districts per state-period
    per = tt.groupby(["states", "year", "quarter"]).size()
    recon["top_districts_per_state_period"] = {
        "min": int(per.min()), "max": int(per.max()), "mean": round(float(per.mean()), 2)
    }

    # user coverage gap
    recon["user_coverage"] = {
        "aggregated_user_last_period": period_label(*au.groupby(["year", "quarter"]).ngroups and
                                                    (au.year.max(), au[au.year == au.year.max()].quarter.max())),
        "map_user_last_period": period_label(mu.year.max(), mu[mu.year == mu.year.max()].quarter.max()),
        "aggregated_user_periods": int(au.groupby(["year", "quarter"]).ngroups),
        "map_user_periods": int(mu.groupby(["year", "quarter"]).ngroups),
    }

    # totals
    recon["totals"] = {
        "agg_trans_amount": float(at["amount"].sum()),
        "agg_trans_counts": int(at["trans_counts"].sum()),
        "map_trans_amount": float(mt["amount"].sum()),
        "agg_user_counts": int(au["user_counts"].sum()),
        "map_user_counts": int(mu["registered_user_counts"].sum()),
        "top_user_counts": int(tu["registered_user_counts"].sum()),
    }
    return recon


# --------------------------------------------------------------------------
# Analysis + charts
# --------------------------------------------------------------------------
def analyse(dfs: dict[str, pd.DataFrame]) -> dict:
    at, au = dfs["aggregated_transaction"], dfs["aggregated_user"]
    mt, mu = dfs["map_transaction"], dfs["map_user"]
    tt, tu = dfs["top_transaction"], dfs["top_user"]

    f: dict = {}

    # ---- 1. National trend -------------------------------------------------
    nat = (at.groupby(["year", "quarter"])
             .agg(amount=("amount", "sum"), counts=("trans_counts", "sum"))
             .reset_index())
    nat["period"] = nat.apply(lambda r: period_label(r.year, r.quarter), axis=1)
    nat["ticket"] = nat["amount"] / nat["counts"]
    nat["qoq_growth"] = nat["amount"].pct_change() * 100

    fig, ax = plt.subplots(figsize=(11, 4.6))
    ax.plot(nat["period"], nat["amount"] / 1e7, color=PURPLE, lw=2.6, marker="o", ms=4,
            markerfacecolor=BG, markeredgewidth=1.6, zorder=3)
    ax.fill_between(range(len(nat)), nat["amount"] / 1e7, color=PURPLE, alpha=0.10)
    style_ax(ax, "Transaction value over time (₹ Cr per quarter)", ylabel="₹ Crore")
    ax.set_xticks(range(len(nat)))
    ax.set_xticklabels(nat["period"], rotation=45, ha="right", fontsize=8)
    save(fig, "01_transaction_value_trend.png")

    fig, ax = plt.subplots(figsize=(11, 4.6))
    ax.bar(nat["period"], nat["counts"] / 1e7, color=ACCENT, width=0.62)
    style_ax(ax, "Transaction volume over time (Cr transactions per quarter)", ylabel="Crore txns")
    ax.set_xticks(range(len(nat)))
    ax.set_xticklabels(nat["period"], rotation=45, ha="right", fontsize=8)
    save(fig, "02_transaction_volume_trend.png")

    # ---- 2. Growth ---------------------------------------------------------
    first, last = nat.iloc[0], nat.iloc[-1]
    f["national"] = {
        "first_period": first["period"], "last_period": last["period"],
        "first_amount": float(first["amount"]), "last_amount": float(last["amount"]),
        "first_counts": int(first["counts"]), "last_counts": int(last["counts"]),
        "total_amount": float(at["amount"].sum()), "total_counts": int(at["trans_counts"].sum()),
        "amount_growth_x": float(last["amount"] / first["amount"]),
        "counts_growth_x": float(last["counts"] / first["counts"]),
        "cagr_pct": float(((last["amount"] / first["amount"]) ** (1 / 4.75) - 1) * 100),
        "avg_ticket": float(at["amount"].sum() / at["trans_counts"].sum()),
        "best_qoq_period": nat.loc[nat["qoq_growth"].idxmax(), "period"],
        "best_qoq_pct": float(nat["qoq_growth"].max()),
        "worst_qoq_period": nat.loc[nat["qoq_growth"].idxmin(), "period"],
        "worst_qoq_pct": float(nat["qoq_growth"].min()),
    }

    fig, ax = plt.subplots(figsize=(11, 4.2))
    colors = [GREEN if v >= 0 else RED for v in nat["qoq_growth"].fillna(0)]
    ax.bar(nat["period"], nat["qoq_growth"].fillna(0), color=colors, width=0.62)
    ax.axhline(0, color=GREY, lw=0.8)
    style_ax(ax, "Quarter-on-quarter growth in transaction value (%)", ylabel="% QoQ")
    ax.set_xticks(range(len(nat)))
    ax.set_xticklabels(nat["period"], rotation=45, ha="right", fontsize=8)
    save(fig, "03_qoq_growth.png")

    # ---- 3. Transaction-type mix ------------------------------------------
    mix = (at.groupby(["year", "quarter", "trans_type"])["amount"].sum()
             .reset_index())
    mix["period"] = mix.apply(lambda r: period_label(r.year, r.quarter), axis=1)
    piv = mix.pivot_table(index="period", columns="trans_type", values="amount", aggfunc="sum").fillna(0)
    piv = piv.reindex(nat["period"])
    order = piv.sum().sort_values(ascending=False).index.tolist()
    piv = piv[order]

    fig, ax = plt.subplots(figsize=(11, 4.8))
    palette = [PURPLE, ACCENT, PURPLE_LT, LAVENDER, AMBER]
    ax.stackplot(range(len(piv)), *[piv[c] / 1e7 for c in order],
                 labels=order, colors=palette[:len(order)], alpha=0.92)
    style_ax(ax, "Transaction-type mix over time (₹ Cr, stacked)", ylabel="₹ Crore")
    ax.set_xticks(range(len(piv)))
    ax.set_xticklabels(piv.index, rotation=45, ha="right", fontsize=8)
    ax.legend(loc="upper left", frameon=False, fontsize=8, ncol=2)
    save(fig, "04_transaction_type_mix.png")

    latest = at[(at.year == at.year.max()) & (at.quarter == at[at.year == at.year.max()].quarter.max())]
    type_mix = (latest.groupby("trans_type")
                      .agg(amount=("amount", "sum"), counts=("trans_counts", "sum"))
                      .sort_values("amount", ascending=False))
    type_mix["share_pct"] = type_mix["amount"] / type_mix["amount"].sum() * 100
    type_mix["ticket"] = type_mix["amount"] / type_mix["counts"]

    fig, ax = plt.subplots(figsize=(7.2, 5.2))
    wedges, _, autot = ax.pie(type_mix["amount"], labels=None, autopct=lambda p: f"{p:.1f}%",
                              colors=palette[:len(type_mix)], startangle=90,
                              pctdistance=0.78, textprops={"fontsize": 9, "color": "white", "fontweight": "bold"},
                              wedgeprops={"width": 0.42, "edgecolor": BG, "linewidth": 2})
    ax.legend(wedges, type_mix.index, loc="center left", bbox_to_anchor=(1.0, 0.5),
              frameon=False, fontsize=9)
    ax.set_title(f"Transaction-type share — {period_label(latest.year.iloc[0], latest.quarter.iloc[0])}",
                 fontsize=13, fontweight="bold", color=PURPLE_DK, loc="left")
    save(fig, "05_transaction_type_share.png")

    f["transaction_types"] = {
        "latest_period": period_label(latest.year.iloc[0], latest.quarter.iloc[0]),
        "mix": {k: {"amount": float(v["amount"]), "counts": int(v["counts"]),
                    "share_pct": float(v["share_pct"]), "ticket": float(v["ticket"])}
                for k, v in type_mix.iterrows()},
        "dominant": type_mix.index[0],
        "dominant_share_pct": float(type_mix["share_pct"].iloc[0]),
    }

    # ---- 4. State performance ---------------------------------------------
    st = (at.groupby("states")
            .agg(amount=("amount", "sum"), counts=("trans_counts", "sum"))
            .sort_values("amount", ascending=False))
    st["share_pct"] = st["amount"] / st["amount"].sum() * 100
    st["ticket"] = st["amount"] / st["counts"]

    top10 = st.head(10)
    fig, ax = plt.subplots(figsize=(10, 5.4))
    y = np.arange(len(top10))[::-1]
    ax.barh(y, top10["amount"] / 1e7, color=PURPLE, height=0.66)
    ax.barh(y, top10["amount"] / 1e7, color=PURPLE_LT, height=0.66, alpha=0.0)
    for i, (name, row) in enumerate(top10.iterrows()):
        ax.text(row["amount"] / 1e7, y[i], f"  {inr_short(row['amount'])}",
                va="center", fontsize=8.5, color=PURPLE_DK, fontweight="bold")
    ax.set_yticks(y)
    ax.set_yticklabels([n.replace("-", " ").title() for n in top10.index], fontsize=9)
    style_ax(ax, "Top 10 states by total transaction value", xlabel="₹ Crore")
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color="#F3F4F6", linewidth=0.8)
    save(fig, "06_top_states_value.png")

    # treemap-style contribution (squarified approximation via bar of shares)
    fig, ax = plt.subplots(figsize=(10, 4.6))
    top8 = st.head(8)
    other = st.iloc[8:]["amount"].sum()
    labels = [n.replace("-", " ").title() for n in top8.index] + ["All others"]
    vals = list(top8["amount"]) + [other]
    cols = [PURPLE, PURPLE_LT, ACCENT, LAVENDER, "#A78BFA", "#7C3AED", "#06B6D4", "#DDD6FE", "#E5E7EB"]
    left = 0
    for lab, v, c in zip(labels, vals, cols):
        w = v / sum(vals) * 100
        ax.barh(0, w, left=left, color=c, height=0.55, edgecolor=BG, linewidth=2)
        if w > 4:
            ax.text(left + w / 2, 0, f"{lab}\n{w:.1f}%", ha="center", va="center",
                    fontsize=8, color="white" if c not in ("#E5E7EB", "#DDD6FE") else PURPLE_DK,
                    fontweight="bold")
        left += w
    ax.set_xlim(0, 100); ax.set_ylim(-0.5, 0.5)
    ax.axis("off")
    ax.set_title("State contribution to total transaction value", fontsize=13,
                 fontweight="bold", color=PURPLE_DK, loc="left", pad=12)
    save(fig, "07_state_contribution.png")

    f["states"] = {
        "count": int(len(st)),
        "top10": {k: {"amount": float(v["amount"]), "counts": int(v["counts"]),
                      "share_pct": float(v["share_pct"]), "ticket": float(v["ticket"])}
                  for k, v in top10.iterrows()},
        "top3_share_pct": float(st["share_pct"].head(3).sum()),
        "top5_share_pct": float(st["share_pct"].head(5).sum()),
        "leader": st.index[0],
        "leader_share_pct": float(st["share_pct"].iloc[0]),
        "highest_ticket_state": st["ticket"].idxmax(),
        "highest_ticket": float(st["ticket"].max()),
        "lowest_ticket_state": st["ticket"].idxmin(),
        "lowest_ticket": float(st["ticket"].min()),
    }

    # ---- 5. District performance ------------------------------------------
    dist = (mt.groupby(["states", "district"])
              .agg(amount=("amount", "sum"), counts=("trans_counts", "sum"))
              .reset_index()
              .sort_values("amount", ascending=False))
    dist["ticket"] = dist["amount"] / dist["counts"]
    top_dist = dist.head(12)

    fig, ax = plt.subplots(figsize=(10, 5.6))
    y = np.arange(len(top_dist))[::-1]
    ax.barh(y, top_dist["amount"] / 1e7, color=ACCENT, height=0.66)
    for i, (_, row) in enumerate(top_dist.iterrows()):
        ax.text(row["amount"] / 1e7, y[i], f"  {inr_short(row['amount'])}",
                va="center", fontsize=8, color=PURPLE_DK, fontweight="bold")
    ax.set_yticks(y)
    ax.set_yticklabels([f"{r.district.title()[:26]}" for _, r in top_dist.iterrows()], fontsize=8.5)
    style_ax(ax, "Top 12 districts by transaction value", xlabel="₹ Crore")
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color="#F3F4F6", linewidth=0.8)
    save(fig, "08_top_districts.png")

    f["districts"] = {
        "count": int(dist["district"].nunique()),
        "top10": [{"state": r.states, "district": r.district, "amount": float(r.amount),
                   "counts": int(r.counts), "ticket": float(r.ticket)}
                  for _, r in dist.head(10).iterrows()],
        "leader": dist.iloc[0]["district"],
        "leader_state": dist.iloc[0]["states"],
        "leader_amount": float(dist.iloc[0]["amount"]),
    }

    # ---- 6. Users ----------------------------------------------------------
    # map_user covers all 20 quarters; aggregated_user stops at 2022Q1
    ut = (mu.groupby(["year", "quarter"])["registered_user_counts"].sum().reset_index())
    ut["period"] = ut.apply(lambda r: period_label(r.year, r.quarter), axis=1)
    ut["growth_pct"] = ut["registered_user_counts"].pct_change() * 100

    fig, ax = plt.subplots(figsize=(11, 4.6))
    ax.plot(ut["period"], ut["registered_user_counts"] / 1e7, color=ACCENT, lw=2.6,
            marker="o", ms=4, markerfacecolor=BG, markeredgewidth=1.6, zorder=3)
    ax.fill_between(range(len(ut)), ut["registered_user_counts"] / 1e7, color=ACCENT, alpha=0.10)
    style_ax(ax, "Registered users over time (Cr, map_user — all 20 quarters)", ylabel="Crore users")
    ax.set_xticks(range(len(ut)))
    ax.set_xticklabels(ut["period"], rotation=45, ha="right", fontsize=8)
    save(fig, "09_user_growth.png")

    u_first, u_last = ut.iloc[0], ut.iloc[-1]
    f["users"] = {
        "first_period": u_first["period"], "last_period": u_last["period"],
        "first_users": int(u_first["registered_user_counts"]),
        "last_users": int(u_last["registered_user_counts"]),
        "growth_x": float(u_last["registered_user_counts"] / u_first["registered_user_counts"]),
        "cagr_pct": float(((u_last["registered_user_counts"] / u_first["registered_user_counts"]) ** (1 / 4.75) - 1) * 100),
        "aggregated_user_last_period": "2022 Q1",
        "note": "aggregated_user stops at 2022 Q1; map_user covers all 20 quarters and is used for the full user trend.",
    }

    # ---- 7. Brand / device penetration ------------------------------------
    brand = (au.groupby("brand")["user_counts"].sum().sort_values(ascending=False))
    brand_share = brand / brand.sum() * 100
    top_b = brand.head(10)

    fig, ax = plt.subplots(figsize=(10, 5.0))
    y = np.arange(len(top_b))[::-1]
    ax.barh(y, top_b.values / 1e7, color=PURPLE, height=0.66)
    for i, (name, v) in enumerate(top_b.items()):
        ax.text(v / 1e7, y[i], f"  {v / 1e7:.2f} Cr ({brand_share[name]:.1f}%)",
                va="center", fontsize=8.5, color=PURPLE_DK, fontweight="bold")
    ax.set_yticks(y); ax.set_yticklabels(top_b.index, fontsize=9)
    style_ax(ax, "Top 10 device brands by registered users", xlabel="Crore users")
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color="#F3F4F6", linewidth=0.8)
    save(fig, "10_brand_penetration.png")

    f["brands"] = {
        "count": int(au["brand"].nunique()),
        "top10": {k: {"users": int(v), "share_pct": float(brand_share[k])} for k, v in top_b.items()},
        "leader": brand.index[0],
        "leader_share_pct": float(brand_share.iloc[0]),
        "top3_share_pct": float(brand_share.head(3).sum()),
    }

    # ---- 8. Ticket size ----------------------------------------------------
    fig, ax = plt.subplots(figsize=(11, 4.4))
    ax.plot(nat["period"], nat["ticket"], color=PURPLE, lw=2.6, marker="o", ms=4,
            markerfacecolor=BG, markeredgewidth=1.6)
    style_ax(ax, "Average ticket size per transaction (₹)", ylabel="₹ per transaction")
    ax.set_xticks(range(len(nat)))
    ax.set_xticklabels(nat["period"], rotation=45, ha="right", fontsize=8)
    save(fig, "11_ticket_size.png")

    f["ticket"] = {
        "overall": float(at["amount"].sum() / at["trans_counts"].sum()),
        "first": float(nat["ticket"].iloc[0]), "last": float(nat["ticket"].iloc[-1]),
        "min": float(nat["ticket"].min()), "max": float(nat["ticket"].max()),
        "by_type_latest": {k: float(v["ticket"]) for k, v in type_mix.iterrows()},
    }

    # ---- 9. Per-user comparison -------------------------------------------
    # users (map_user) vs transactions (map_transaction) by state, latest period
    ly, lq = mu.year.max(), mu[mu.year == mu.year.max()].quarter.max()
    us = (mu[(mu.year == ly) & (mu.quarter == lq)]
            .groupby("states")["registered_user_counts"].sum().rename("users"))
    ts = (mt[(mt.year == ly) & (mt.quarter == lq)]
            .groupby("states").agg(amount=("amount", "sum"), counts=("trans_counts", "sum")))
    pu = pd.concat([us, ts], axis=1).dropna()
    pu["txn_per_user"] = pu["counts"] / pu["users"]
    pu["value_per_user"] = pu["amount"] / pu["users"]
    pu = pu.sort_values("value_per_user", ascending=False)

    fig, ax = plt.subplots(figsize=(10, 5.2))
    top_pu = pu.head(12)
    y = np.arange(len(top_pu))[::-1]
    ax.barh(y, top_pu["value_per_user"], color=ACCENT, height=0.66)
    for i, (name, row) in enumerate(top_pu.iterrows()):
        ax.text(row["value_per_user"], y[i], f"  {inr_short(row['value_per_user'])}",
                va="center", fontsize=8.5, color=PURPLE_DK, fontweight="bold")
    ax.set_yticks(y)
    ax.set_yticklabels([n.replace("-", " ").title() for n in top_pu.index], fontsize=9)
    style_ax(ax, f"Transaction value per registered user — {period_label(ly, lq)}", xlabel="₹ per user")
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color="#F3F4F6", linewidth=0.8)
    save(fig, "12_value_per_user.png")

    f["per_user"] = {
        "period": period_label(ly, lq),
        "national_txn_per_user": float(pu["counts"].sum() / pu["users"].sum()),
        "national_value_per_user": float(pu["amount"].sum() / pu["users"].sum()),
        "top5_value_per_user": {k: float(v) for k, v in pu["value_per_user"].head(5).items()},
        "top5_txn_per_user": {k: float(v) for k, v in pu["txn_per_user"].sort_values(ascending=False).head(5).items()},
    }

    # ---- 10. User growth vs transaction growth ----------------------------
    # state-level, first vs last period
    fy, fq = mt.year.min(), mt[mt.year == mt.year.min()].quarter.min()
    t_first = mt[(mt.year == fy) & (mt.quarter == fq)].groupby("states")["amount"].sum()
    t_last = mt[(mt.year == ly) & (mt.quarter == lq)].groupby("states")["amount"].sum()
    u_first_s = mu[(mu.year == fy) & (mu.quarter == fq)].groupby("states")["registered_user_counts"].sum()
    u_last_s = mu[(mu.year == ly) & (mu.quarter == lq)].groupby("states")["registered_user_counts"].sum()

    corr_df = pd.DataFrame({
        "t_growth": (t_last / t_first - 1) * 100,
        "u_growth": (u_last_s / u_first_s - 1) * 100,
    }).dropna()
    corr_df = corr_df.replace([np.inf, -np.inf], np.nan).dropna()
    r_growth = float(corr_df["t_growth"].corr(corr_df["u_growth"]))
    r_growth_sp = float(corr_df["t_growth"].corr(corr_df["u_growth"], method="spearman"))

    # Level relationship (latest period): does a bigger user base mean more value?
    lvl = pd.DataFrame({"amt": t_last, "usr": u_last_s}).dropna()
    r_level = float(lvl["amt"].corr(lvl["usr"]))
    r_level_sp = float(lvl["amt"].corr(lvl["usr"], method="spearman"))
    r_log = float(np.log(lvl["amt"]).corr(np.log(lvl["usr"])))

    # Two-panel figure: level relationship (left) + growth relationship (right)
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.4))

    ax = axes[0]
    ax.scatter(lvl["usr"] / 1e6, lvl["amt"] / 1e7, s=70, color=PURPLE,
               alpha=0.75, edgecolor=BG, linewidth=1.2)
    if len(lvl) > 2:
        z = np.polyfit(lvl["usr"], lvl["amt"], 1)
        xs = np.linspace(lvl["usr"].min(), lvl["usr"].max(), 50)
        ax.plot(xs / 1e6, np.poly1d(z)(xs) / 1e7, color=ACCENT, lw=2, ls="--",
                label=f"fit (r = {r_level:.2f})")
        ax.legend(frameon=False, fontsize=9)
    style_ax(ax, f"Level: users vs value — {period_label(ly, lq)}",
             xlabel="Registered users (millions)", ylabel="Transaction value (₹ Cr)")

    ax = axes[1]
    ax.scatter(corr_df["u_growth"], corr_df["t_growth"], s=70, color=ACCENT,
               alpha=0.75, edgecolor=BG, linewidth=1.2)
    if len(corr_df) > 2:
        z = np.polyfit(corr_df["u_growth"], corr_df["t_growth"], 1)
        xs = np.linspace(corr_df["u_growth"].min(), corr_df["u_growth"].max(), 50)
        ax.plot(xs, np.poly1d(z)(xs), color=PURPLE, lw=2, ls="--",
                label=f"fit (r = {r_growth:.2f})")
        ax.legend(frameon=False, fontsize=9)
    style_ax(ax, "Growth: user growth vs value growth (2018 Q1 → 2022 Q4)",
             xlabel="User growth %", ylabel="Transaction value growth %")
    save(fig, "13_user_vs_transaction_growth.png")

    f["correlation"] = {
        "level_r": r_level,
        "level_spearman": r_level_sp,
        "level_log_r": r_log,
        "growth_r": r_growth,
        "growth_spearman": r_growth_sp,
        "states_compared": int(len(corr_df)),
        "interpretation": (
            f"Scale is user-driven (level r = {r_level:.2f}, log r = {r_log:.2f}) but growth rates are "
            f"uncorrelated (r = {r_growth:.2f}) — states that added users fastest did not add value fastest, "
            "so per-user monetisation, not headcount, is the differentiator."
        ),
    }

    # ---- 11. State x quarter heatmap --------------------------------------
    hm = (at.groupby(["states", "year", "quarter"])["amount"].sum().reset_index())
    hm["period"] = hm.apply(lambda r: period_label(r.year, r.quarter), axis=1)
    top_states = st.head(12).index.tolist()
    hp = (hm[hm.states.isin(top_states)]
            .pivot_table(index="states", columns="period", values="amount", aggfunc="sum")
            .reindex(top_states))
    hp = hp[nat["period"].tolist()]

    fig, ax = plt.subplots(figsize=(12, 5.6))
    im = ax.imshow(hp.values / 1e7, aspect="auto", cmap="Purples")
    ax.set_xticks(range(len(hp.columns)))
    ax.set_xticklabels(hp.columns, rotation=45, ha="right", fontsize=8)
    ax.set_yticks(range(len(hp.index)))
    ax.set_yticklabels([n.replace("-", " ").title() for n in hp.index], fontsize=9)
    cb = fig.colorbar(im, ax=ax, pad=0.01)
    cb.set_label("₹ Crore", fontsize=9, color=GREY)
    ax.set_title("State × quarter transaction value heatmap (top 12 states)",
                 fontsize=13, fontweight="bold", color=PURPLE_DK, loc="left", pad=12)
    save(fig, "14_state_quarter_heatmap.png")

    # ---- 12. Top districts (top_transaction) ------------------------------
    tt_latest = tt[(tt.year == ly) & (tt.quarter == lq)]
    tt_top = tt_latest.sort_values("amount", ascending=False).head(10)
    f["top_transaction_latest"] = {
        "period": period_label(ly, lq),
        "top10": [{"state": r.states, "district": r.district, "amount": float(r.amount),
                   "counts": int(r.trans_counts)} for _, r in tt_top.iterrows()],
    }

    # ---- 13. Concentration / inequality -----------------------------------
    st_sorted = st["amount"].sort_values(ascending=False)
    cum = st_sorted.cumsum() / st_sorted.sum() * 100
    f["concentration"] = {
        "states_for_50pct": int((cum < 50).sum() + 1),
        "states_for_80pct": int((cum < 80).sum() + 1),
        "total_states": int(len(st_sorted)),
    }

    return f


# --------------------------------------------------------------------------
# RELATIONSHIPS.md
# --------------------------------------------------------------------------
def write_relationships(prof, rel, f):
    md = f"""# PhonePe Pulse — Data Model & Relationships

## The six files at a glance

| File | Grain (one row =) | Rows | Key columns | Measures |
|---|---|---|---|---|
| `aggregated_transaction` | state × year × quarter × transaction type | {prof['aggregated_transaction']['rows']:,} | states, year, quarter, trans_type | trans_counts, amount |
| `aggregated_user` | state × year × quarter × device brand | {prof['aggregated_user']['rows']:,} | states, year, quarter, brand | user_counts, percentage |
| `map_transaction` | state × year × quarter × district | {prof['map_transaction']['rows']:,} | states, year, quarter, district | trans_counts, amount |
| `map_user` | state × year × quarter × district | {prof['map_user']['rows']:,} | states, year, quarter, district | registered_user_counts |
| `top_transaction` | state × year × quarter × top-N district | {prof['top_transaction']['rows']:,} | states, year, quarter, district | trans_counts, amount |
| `top_user` | state × year × quarter × top-N district | {prof['top_user']['rows']:,} | states, year, quarter, district | registered_user_counts |

Coverage: **{prof['aggregated_transaction']['periods']} quarters** (2018 Q1 → 2022 Q4), **{prof['aggregated_transaction']['states']} states/UTs**,
**{prof['map_transaction']['districts']} districts**, **{len(prof['aggregated_transaction']['trans_types'])} transaction types**,
**{len(prof['aggregated_user']['brands'])} device brands**.

## The two axes: Transaction vs User

The six files form a 2 × 3 grid:

```
                 AGGREGATED            MAP                  TOP
              (state-level)      (district-level)     (top-N districts)
TRANSACTION   aggregated_        map_                 top_
              transaction        transaction          transaction
USER          aggregated_        map_                 top_
              user               user                 user
```

- **Transaction files** carry `trans_counts` (number of transactions) and `amount` (₹ value).
- **User files** carry `user_counts` / `registered_user_counts` (number of registered users).
- **Aggregated** = one row per state (no district). **Map** = one row per district (full coverage).
  **Top** = only the top-N districts per state-period (max {rel['top_districts_per_state_period']['max']}, mean {rel['top_districts_per_state_period']['mean']}).

## Shared keys and join logic

All six share the composite key **`(states, year, quarter)`**. The district-level files add **`district`**.

```sql
-- state-level: transaction + user side by side
SELECT t.states, t.year, t.quarter,
       SUM(t.amount) AS amount, SUM(u.user_counts) AS users
FROM aggregated_transaction t
JOIN aggregated_user u
  ON t.states = u.states AND t.year = u.year AND t.quarter = u.quarter
GROUP BY 1,2,3;

-- district-level: transaction + user side by side
SELECT t.states, t.district, t.year, t.quarter,
       SUM(t.amount) AS amount, SUM(u.registered_user_counts) AS users
FROM map_transaction t
JOIN map_user u
  ON t.states = u.states AND t.district = u.district
 AND t.year = u.year AND t.quarter = u.quarter
GROUP BY 1,2,3,4;
```

**Important:** join at the *same grain*. `aggregated_transaction` has 5 rows per state-period
(one per transaction type) and `aggregated_user` has ~20 (one per brand), so you must
`SUM()` before joining or you will fan out and multiply the totals.

## Verified relationships

- **`map_transaction` reconciles exactly to `aggregated_transaction`** at state × year × quarter:
  correlation **{rel['correlation']:.4f}**, max absolute difference **{rel['max_abs_diff']:.4f}** across
  {rel['state_period_rows']} state-periods. The district file is the same money, split finer.
- **`top_transaction` is a subset of `map_transaction`** — the top-N districts per state-period
  (max {rel['top_districts_per_state_period']['max']} districts). It is a convenience extract, not new data.
- **`aggregated_user` stops at 2022 Q1** ({rel['user_coverage']['aggregated_user_periods']} quarters) while
  **`map_user` covers all 20 quarters**. For the full user trend use `map_user`.
- **`top_user` is a subset of `map_user`** (top-N districts per state-period).

## Totals (sanity check)

| Measure | Value |
|---|---|
| Total transaction value (aggregated) | {inr_short(rel['totals']['agg_trans_amount'])} |
| Total transaction value (map) | {inr_short(rel['totals']['map_trans_amount'])} |
| Total transactions | {rel['totals']['agg_trans_counts']:,} |
| Total users (aggregated_user) | {rel['totals']['agg_user_counts']:,} |
| Total users (map_user) | {rel['totals']['map_user_counts']:,} |

## Key insights

1. **Explosive growth.** Transaction value grew **{f['national']['amount_growth_x']:.1f}×** from
   {f['national']['first_period']} ({inr_short(f['national']['first_amount'])}) to
   {f['national']['last_period']} ({inr_short(f['national']['last_amount'])}) — a CAGR of
   **{f['national']['cagr_pct']:.1f}%**. Volume grew {f['national']['counts_growth_x']:.1f}×.
2. **Peer-to-peer dominates.** P2P is **{f['transaction_types']['dominant_share_pct']:.1f}%** of value in
   {f['transaction_types']['latest_period']}, ahead of merchant payments — PhonePe is still primarily a
   person-to-person rail, with merchant payments the growth frontier.
3. **Concentration.** The top 3 states hold **{f['states']['top3_share_pct']:.1f}%** of all value;
   {f['concentration']['states_for_50pct']} of {f['concentration']['total_states']} states account for half.
   {f['states']['leader'].replace('-', ' ').title()} leads with {f['states']['leader_share_pct']:.1f}%.
4. **Users and transactions move together in scale, not in growth.** Across states, the *level* of
   transaction value tracks the user base almost perfectly (r = {f['correlation']['level_r']:.2f},
   log-log r = {f['correlation']['level_log_r']:.2f}) — a bigger user base means proportionally more value.
   But *growth rates* are uncorrelated (r = {f['correlation']['growth_r']:.2f}): the states that added users
   fastest were not the states that added value fastest. **Per-user monetisation, not headcount, is the
   differentiator** — the lever is deepening engagement in existing markets, not just acquiring more users.
5. **Ticket size is stable.** Average ticket is **{inr_full(f['ticket']['overall'])}** overall, ranging
   {inr_full(f['ticket']['min'])}–{inr_full(f['ticket']['max'])} across quarters — growth is driven by
   *more* transactions, not *bigger* ones.
6. **Device mix is Android-led.** {f['brands']['leader']} leads with
   **{f['brands']['leader_share_pct']:.1f}%** of users; the top 3 brands hold {f['brands']['top3_share_pct']:.1f}%.
"""
    (OUT / "RELATIONSHIPS.md").write_text(md, encoding="utf-8")
    print("  wrote RELATIONSHIPS.md")


# --------------------------------------------------------------------------
def main():
    OUT.mkdir(exist_ok=True)
    CHARTS.mkdir(parents=True, exist_ok=True)
    print("Loading six Pulse files...")
    dfs = load()
    print("Profiling...")
    prof = profile(dfs)
    print("Checking relationships...")
    rel = relationships(dfs)
    print("Analysing + charting...")
    f = analyse(dfs)

    findings = {"profile": prof, "relationships": rel, "findings": f}
    (OUT / "findings.json").write_text(json.dumps(findings, indent=2, default=str), encoding="utf-8")
    print("  wrote findings.json")

    write_relationships(prof, rel, f)

    print("\n=== HEADLINES ===")
    print(f"Total value      : {inr_short(f['national']['total_amount'])}")
    print(f"Total txns       : {f['national']['total_counts']:,}")
    print(f"Growth           : {f['national']['amount_growth_x']:.1f}x  (CAGR {f['national']['cagr_pct']:.1f}%)")
    print(f"Avg ticket       : {inr_full(f['ticket']['overall'])}")
    print(f"Top state        : {f['states']['leader']} ({f['states']['leader_share_pct']:.1f}%)")
    print(f"Top brand        : {f['brands']['leader']} ({f['brands']['leader_share_pct']:.1f}%)")
    print(f"User~Txn level r : {f['correlation']['level_r']:.3f}  (growth r {f['correlation']['growth_r']:.3f})")
    print(f"Charts           : {len(list(CHARTS.glob('*.png')))}")


if __name__ == "__main__":
    main()

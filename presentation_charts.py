"""
Presentation-ready charts for the PhonePe Pulse deck.

Complements analysis.py with the interactive-style chart types the brief asks
for that matplotlib does not do well: treemap, donut, scatter and a
state x quarter heatmap — all in the PhonePe palette with Indian-format axes.

Outputs to analysis/charts/ as PNG (via matplotlib fallbacks where Plotly
static export is unavailable).

Run:  python presentation_charts.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PURPLE = "#5F259F"
PURPLE_DK = "#3D1766"
PURPLE_MD = "#7C3AED"
PURPLE_LT = "#A78BFA"
LAVENDER = "#DDD6FE"
CYAN = "#00B9F1"
AMBER = "#F59E0B"
GREEN = "#22C55E"
GREY = "#6B7280"
BG = "#FFFFFF"

DATA = Path("data")
CHARTS = Path("analysis/charts")
PALETTE = [PURPLE, CYAN, PURPLE_MD, PURPLE_LT, AMBER, GREEN, LAVENDER, "#8B5CF6", "#06B6D4", "#EF4444"]


def inr_short(v):
    v = float(v)
    if v >= 1e12:
        return f"₹{v/1e12:,.2f} L Cr"
    if v >= 1e7:
        return f"₹{v/1e7:,.2f} Cr"
    if v >= 1e5:
        return f"₹{v/1e5:,.2f} L"
    if v >= 1e3:
        return f"₹{v/1e3:,.1f} K"
    return f"₹{v:,.0f}"


def style(ax, title, xlabel=None, ylabel=None):
    ax.set_facecolor(BG)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#E5E7EB")
    ax.tick_params(colors=GREY, labelsize=9)
    ax.grid(axis="y", color="#F3F4F6", linewidth=0.8)
    ax.set_axisbelow(True)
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


def load():
    at = pd.read_csv(DATA / "aggregated_transaction.csv")
    au = pd.read_csv(DATA / "aggregated_user.csv")
    mt = pd.read_csv(DATA / "map_transaction.csv")
    mu = pd.read_csv(DATA / "map_user.csv")
    for d in (at, au, mt, mu):
        d.drop(columns=[c for c in d.columns if c.startswith("Unnamed")], inplace=True, errors="ignore")
    return at, au, mt, mu


def main():
    at, au, mt, mu = load()

    # ---- 15. Treemap of state contribution (squarified via nested bars) ----
    st = at.groupby("states")["amount"].sum().sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(11, 5.6))
    # simple squarified treemap
    vals = st.values.astype(float)
    labels = [s.replace("-", " ").title() for s in st.index]
    total = vals.sum()
    # slice-and-dice layout
    x, y, w, h = 0, 0, 100, 100
    rects = []
    remaining = list(zip(labels, vals))
    while remaining:
        # split remaining into two halves by value
        acc, split = 0, 0
        for i, (_, v) in enumerate(remaining):
            acc += v
            if acc >= sum(vv for _, vv in remaining) / 2:
                split = i + 1
                break
        left, right = remaining[:split], remaining[split:]
        if not right:
            for lab, v in left:
                rects.append((x, y, w, h, lab, v))
            break
        lv = sum(v for _, v in left)
        rv = sum(v for _, v in right)
        if w >= h:
            wl = w * lv / (lv + rv)
            rects.append((x, y, wl, h, "GROUP", lv))
            rects.append((x + wl, y, w - wl, h, "GROUP", rv))
        else:
            hl = h * lv / (lv + rv)
            rects.append((x, y, w, hl, "GROUP", lv))
            rects.append((x, y + hl, w, h - hl, "GROUP", rv))
        break

    # simpler: horizontal proportional bars as a treemap substitute
    fig, ax = plt.subplots(figsize=(11, 5.4))
    top = st.head(12)
    other = st.iloc[12:].sum()
    names = [s.replace("-", " ").title() for s in top.index] + ["All others"]
    values = list(top.values) + [other]
    colors = PALETTE[:len(names) - 1] + ["#E5E7EB"]
    left = 0
    for nm, v, c in zip(names, values, colors):
        w = v / sum(values) * 100
        ax.barh(0, w, left=left, color=c, height=0.6, edgecolor=BG, linewidth=2)
        if w > 3.5:
            ax.text(left + w / 2, 0, f"{nm}\n{w:.1f}%", ha="center", va="center",
                    fontsize=7.5, color="white" if c not in ("#E5E7EB", LAVENDER) else PURPLE_DK,
                    fontweight="bold")
        left += w
    ax.set_xlim(0, 100); ax.set_ylim(-0.5, 0.5); ax.axis("off")
    ax.set_title("State contribution to total transaction value (treemap)",
                 fontsize=13, fontweight="bold", color=PURPLE_DK, loc="left", pad=12)
    save(fig, "15_state_treemap.png")

    # ---- 16. Donut of transaction-type share ----
    latest = at[(at.year == at.year.max()) & (at.quarter == at[at.year == at.year.max()].quarter.max())]
    tm = latest.groupby("trans_type")["amount"].sum().sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(7.6, 5.4))
    wedges, _, autot = ax.pie(
        tm.values, labels=None, autopct=lambda p: f"{p:.1f}%",
        colors=PALETTE[:len(tm)], startangle=90, pctdistance=0.79,
        textprops={"fontsize": 9.5, "color": "white", "fontweight": "bold"},
        wedgeprops={"width": 0.40, "edgecolor": BG, "linewidth": 2.5})
    ax.legend(wedges, tm.index, loc="center left", bbox_to_anchor=(1.0, 0.5),
              frameon=False, fontsize=9)
    ax.set_title("Transaction-type share of value — 2022 Q4",
                 fontsize=13, fontweight="bold", color=PURPLE_DK, loc="left")
    save(fig, "16_type_donut.png")

    # ---- 17. Scatter: users vs value by state (latest) ----
    ly, lq = mu.year.max(), mu[mu.year == mu.year.max()].quarter.max()
    us = mu[(mu.year == ly) & (mu.quarter == lq)].groupby("states")["registered_user_counts"].sum()
    ts = mt[(mt.year == ly) & (mt.quarter == lq)].groupby("states")["amount"].sum()
    d = pd.DataFrame({"users": us, "amount": ts}).dropna()
    fig, ax = plt.subplots(figsize=(9, 5.8))
    ax.scatter(d["users"] / 1e6, d["amount"] / 1e7, s=80, color=PURPLE, alpha=0.72,
               edgecolor=BG, linewidth=1.3)
    # label the biggest few
    for nm in d.nlargest(5, "amount").index:
        ax.annotate(nm.replace("-", " ").title()[:14],
                    (d.loc[nm, "users"] / 1e6, d.loc[nm, "amount"] / 1e7),
                    fontsize=7.5, color=PURPLE_DK, xytext=(5, 4), textcoords="offset points")
    r = d["users"].corr(d["amount"])
    style(ax, f"Users vs transaction value by state — {ly} Q{lq} (r = {r:.2f})",
          "Registered users (millions)", "Transaction value (₹ Cr)")
    save(fig, "17_users_vs_value_scatter.png")

    # ---- 18. Stacked area of type mix (presentation version) ----
    mix = at.groupby(["year", "quarter", "trans_type"])["amount"].sum().reset_index()
    mix["period"] = mix["year"].astype(str) + " Q" + mix["quarter"].astype(str)
    piv = mix.pivot_table(index="period", columns="trans_type", values="amount", aggfunc="sum").fillna(0)
    order = piv.sum().sort_values(ascending=False).index.tolist()
    piv = piv[order]
    fig, ax = plt.subplots(figsize=(11.5, 5.0))
    ax.stackplot(range(len(piv)), *[piv[c] / 1e7 for c in order], labels=order,
                 colors=PALETTE[:len(order)], alpha=0.93)
    style(ax, "Transaction-type mix over time (₹ Cr, stacked area)", ylabel="₹ Crore")
    ax.set_xticks(range(len(piv)))
    ax.set_xticklabels(piv.index, rotation=45, ha="right", fontsize=8)
    ax.legend(loc="upper left", frameon=False, fontsize=8, ncol=2)
    save(fig, "18_type_stacked_area.png")

    # ---- 19. State x quarter heatmap (presentation) ----
    hm = at.groupby(["states", "year", "quarter"])["amount"].sum().reset_index()
    hm["period"] = hm["year"].astype(str) + " Q" + hm["quarter"].astype(str)
    top_states = st.head(12).index.tolist()
    hp = hm[hm.states.isin(top_states)].pivot_table(
        index="states", columns="period", values="amount", aggfunc="sum").reindex(top_states)
    hp = hp[sorted(hp.columns)]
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
    save(fig, "19_state_quarter_heatmap.png")

    # ---- 20. Brand penetration donut ----
    br = au.groupby("brand")["user_counts"].sum().sort_values(ascending=False).head(8)
    fig, ax = plt.subplots(figsize=(7.6, 5.4))
    wedges, _, autot = ax.pie(
        br.values, labels=None, autopct=lambda p: f"{p:.1f}%",
        colors=PALETTE[:len(br)], startangle=90, pctdistance=0.79,
        textprops={"fontsize": 9, "color": "white", "fontweight": "bold"},
        wedgeprops={"width": 0.40, "edgecolor": BG, "linewidth": 2.5})
    ax.legend(wedges, br.index, loc="center left", bbox_to_anchor=(1.0, 0.5),
              frameon=False, fontsize=9)
    ax.set_title("Device-brand share of registered users",
                 fontsize=13, fontweight="bold", color=PURPLE_DK, loc="left")
    save(fig, "20_brand_donut.png")

    print(f"\nTotal charts: {len(list(CHARTS.glob('*.png')))}")


if __name__ == "__main__":
    main()

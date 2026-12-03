"""
Build the SQLite database the Streamlit app queries.

Loads the six PhonePe Pulse CSVs from data/ into a single `phonepe.db` with
clean column names, a `period` helper column and indexes on the join keys.

Run:  python build_db.py
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

DATA = Path("data")
DB = Path("phonepe.db")

# file -> (table name, rename map)
TABLES = {
    "aggregated_transaction": ("agg_transaction", {
        "states": "state", "trans_type": "trans_type",
        "trans_counts": "trans_count", "amount": "amount",
    }),
    "aggregated_user": ("agg_user", {
        "states": "state", "brand": "brand",
        "user_counts": "user_count", "percentage": "percentage",
    }),
    "map_transaction": ("map_transaction", {
        "states": "state", "district": "district",
        "trans_counts": "trans_count", "amount": "amount",
    }),
    "map_user": ("map_user", {
        "states": "state", "district": "district",
        "registered_user_counts": "user_count",
    }),
    "top_transaction": ("top_transaction", {
        "states": "state", "district": "district",
        "trans_counts": "trans_count", "amount": "amount",
    }),
    "top_user": ("top_user", {
        "states": "state", "district": "district",
        "registered_user_counts": "user_count",
    }),
}


def build() -> None:
    if DB.exists():
        DB.unlink()
    con = sqlite3.connect(DB)

    for src, (table, rename) in TABLES.items():
        df = pd.read_csv(DATA / f"{src}.csv")
        df = df.loc[:, ~df.columns.str.startswith("Unnamed")]
        df = df.rename(columns=rename)
        df["period"] = df["year"].astype(str) + " Q" + df["quarter"].astype(str)
        df["state_label"] = df["state"].str.replace("-", " ", regex=False).str.title()
        df.to_sql(table, con, index=False)
        print(f"  {table:18s} {len(df):>7,} rows  {list(df.columns)}")

    cur = con.cursor()
    for table in [t for t, _ in TABLES.values()]:
        cur.execute(f"CREATE INDEX idx_{table}_keys ON {table}(state, year, quarter)")
        if table in ("map_transaction", "map_user", "top_transaction", "top_user"):
            cur.execute(f"CREATE INDEX idx_{table}_district ON {table}(district)")
    con.commit()

    # quick sanity totals
    for t in ("agg_transaction", "map_transaction"):
        amt = cur.execute(f"SELECT SUM(amount) FROM {t}").fetchone()[0]
        print(f"  {t} total amount: {amt:,.0f}")
    con.close()
    print(f"\nBuilt {DB} ({DB.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    build()

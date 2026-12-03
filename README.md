# 💜 PhonePe Pulse — India Payments Analytics

An end-to-end analytics project on the **PhonePe Pulse** dataset: six CSVs covering
India's digital payments from **2018 Q1 to 2022 Q4** across **36 states/UTs**,
**723 districts**, **5 transaction types** and **20 device brands**.

It ships a full data analysis, a set of presentation-ready charts, and a
**Streamlit app styled as a PhonePe replica** — signature purple on white,
rounded cards, an interactive India map, Indian-system currency everywhere,
and a free-text question box that answers from the data.

---

## ✨ What's inside

| Area | What you get |
|---|---|
| **Analysis** | `analysis.py` — profiles all six files, documents how they relate, and produces 14 charts + `findings.json` + `RELATIONSHIPS.md` |
| **Presentation charts** | `presentation_charts.py` — 6 more chart types (treemap, donut, scatter, stacked area, heatmap) → 20 charts total |
| **App** | `app.py` — 6-page Streamlit app with PhonePe theme, India map, filters, Q&A and data explorer |
| **Question engine** | `nl2sql.py` — LLM-backed when an API key is set, otherwise a strong rule-based parser |
| **Data** | `build_db.py` — loads the six CSVs into `phonepe.db` (SQLite) with indexes |
| **Docs** | `README.md`, `DEPLOY.md`, `analysis/RELATIONSHIPS.md` |

---

## 📊 The data model in one picture

```
                 AGGREGATED            MAP                  TOP
              (state-level)      (district-level)     (top-N districts)
TRANSACTION   aggregated_        map_                 top_
              transaction        transaction          transaction
USER          aggregated_        map_                 top_
              user               user                 user
```

All six share the key **`(state, year, quarter)`**; the district files add **`district`**.

**Verified relationships**
- `map_transaction` reconciles **exactly** to `aggregated_transaction` (correlation 1.0000, max diff < ₹0.03).
- `top_transaction` / `top_user` are the **top-N districts** per state-period (max 10) — a subset, not new data.
- `aggregated_user` stops at **2022 Q1**; `map_user` covers **all 20 quarters** — use `map_user` for the full user trend.

Full detail, join SQL and insights: **[`analysis/RELATIONSHIPS.md`](analysis/RELATIONSHIPS.md)**

---

## 🚀 Run locally

```bash
# 1. install
pip install -r requirements.txt

# 2. (optional) rebuild the database from the CSVs
python build_db.py

# 3. run the app
streamlit run app.py
```

The app opens at `http://localhost:8501`. `phonepe.db` is committed, so step 2 is
only needed if you change the data.

### Rebuild the analysis

```bash
python analysis.py            # 14 charts + findings.json + RELATIONSHIPS.md
python presentation_charts.py # 6 more charts → 20 total
```

---

## 🗺️ App pages

| # | Page | What it shows |
|---|---|---|
| 1 | **Overview** | Headline KPIs, value & volume trends, transaction-type mix |
| 2 | **Transactions** | Ticket size, value by type, state × quarter heatmap |
| 3 | **Users** | User growth, brand penetration, transactions per user |
| 4 | **India Map** | Choropleth (value/volume toggle) + district drill-down |
| 5 | **Top Performers** | Top states, districts and brands, with a downloadable table |
| 6 | **Insights** | Free-text question box + data explorer |

**Navigation:** sidebar selector plus **← Previous / Next →** buttons on every page.
Page, filters and the last question persist in `st.session_state`.

**Filters** (sidebar, apply everywhere): year, quarter, state, transaction type,
device brand — with active-filter chips, a Reset button and a live row count.

---

## 💬 The question engine

`nl2sql.ask("Which state has the highest transaction value?")` returns an `Answer`
with the SQL, the result table, a one-line sentence and a suggested chart.

**Two engines:**
1. **LLM** — used automatically when `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` or
   `GEMINI_API_KEY` is set. Schema-aware prompt, SELECT-only validation, one
   self-repair retry on error.
2. **Rule engine** — no key needed. Detects metric, group-by dimension, time
   grain, filters, ordering and limit independently, then assembles SQL.

**Optional API key setup:**
```bash
export OPENAI_API_KEY="sk-..."        # or ANTHROPIC_API_KEY / GEMINI_API_KEY
```
On Streamlit Community Cloud, add it under **Settings → Secrets**:
```toml
OPENAI_API_KEY = "sk-..."
```

---

## 💰 Indian number system

Every ₹ value goes through `fmt.py` — `₹12.34 Cr`, `₹4.56 L`, `₹1,23,45,678` —
consistently across KPI cards, tables, tooltips and chart axes.

---

## 📁 Project structure

```
phonepe/
├── app.py                    # Streamlit app (6 pages)
├── nl2sql.py                 # question engine (LLM + rules)
├── build_db.py               # CSV → SQLite
├── analysis.py               # full analysis + 14 charts
├── presentation_charts.py    # 6 more chart types
├── fmt.py                    # Indian currency formatting
├── theme.py                  # CSS, logo, Plotly template
├── requirements.txt
├── .streamlit/config.toml    # PhonePe theme for native widgets
├── .gitignore
├── README.md
├── DEPLOY.md
├── phonepe.db                # SQLite (committed, 5.6 MB)
├── data/                     # the six source CSVs
│   ├── aggregated_transaction.csv
│   ├── aggregated_user.csv
│   ├── map_transaction.csv
│   ├── map_user.csv
│   ├── top_transaction.csv
│   └── top_user.csv
├── assets/
│   └── india_states.geojson  # simplified India states (0.45 MB)
└── analysis/
    ├── charts/               # 20 PNG charts
    ├── findings.json
    └── RELATIONSHIPS.md
```

---

## 🔑 Headline findings

- **₹121.41 lakh crore** in total transaction value across **71.7 billion** transactions.
- Value grew **110×** from 2018 Q1 to 2022 Q4 — a **169% CAGR**.
- **Peer-to-peer payments** dominate at **~77%** of value; merchant payments are the growth frontier.
- **Telangana** leads with **13.6%** of value; the top 3 states hold **~35%**.
- **Xiaomi** leads device share at **25.1%** — an Android-first, value-phone user base.
- Average ticket is stable at **₹1,693** — growth is driven by *more* transactions, not bigger ones.
- **Scale is user-driven** (level r = 0.86, log-log r = 0.99) but **growth rates are uncorrelated** (r = 0.01) — per-user monetisation, not headcount, is the differentiator.

---

## 📦 Deploy

See **[`DEPLOY.md`](DEPLOY.md)** for the exact git commands and the
Streamlit Community Cloud steps.

---

## 📄 License

Data © PhonePe (public Pulse dataset). Code provided for educational use.

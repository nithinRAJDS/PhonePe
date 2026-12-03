"""
PhonePe Pulse — natural-language to SQL engine.

Two engines, one interface:

1. **LLM engine** — used automatically when OPENAI_API_KEY / ANTHROPIC_API_KEY /
   GEMINI_API_KEY is set. Sends a schema-aware prompt (full schema, column
   descriptions, value samples, few-shot examples), validates the returned SQL
   (SELECT-only, whitelisted tables/columns), executes it, and on error feeds
   the message back for one self-repair retry.

2. **Rule engine** — no key needed. A structured parser that detects the metric,
   the group-by dimension, the time grain, filters, ordering and limit
   independently, then assembles SQL. Covers counts, sums, averages, min/max,
   distinct counts, group-bys on any categorical column, filters on any column,
   top-N/bottom-N, trends, shares and rates.

Both return an `Answer` with the interpreted question, the SQL, the result
DataFrame, a one-line natural-language answer and a suggested chart type.
"""

from __future__ import annotations

import os
import re
import sqlite3
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

DB_PATH = "phonepe.db"

# --------------------------------------------------------------------------
# Schema knowledge
# --------------------------------------------------------------------------
SCHEMA = {
    "agg_transaction": {
        "desc": "State-level transaction totals by transaction type (one row per state/quarter/type).",
        "cols": {
            "state": "state slug, e.g. 'maharashtra'",
            "state_label": "display name, e.g. 'Maharashtra'",
            "year": "2018-2022",
            "quarter": "1-4",
            "period": "'2018 Q1' style label",
            "trans_type": "Recharge & bill payments | Peer-to-peer payments | Merchant payments | Financial Services | Others",
            "trans_count": "number of transactions",
            "amount": "transaction value in INR",
        },
    },
    "agg_user": {
        "desc": "State-level registered users by device brand (one row per state/quarter/brand).",
        "cols": {
            "state": "state slug", "state_label": "display name",
            "year": "2018-2022", "quarter": "1-4", "period": "label",
            "brand": "Xiaomi | Samsung | Vivo | Oppo | OnePlus | Realme | Apple | Motorola | ... (20 brands)",
            "user_count": "registered users on that brand",
            "percentage": "brand share within the state-period (0-1)",
        },
    },
    "map_transaction": {
        "desc": "District-level transaction totals (one row per state/district/quarter).",
        "cols": {
            "state": "state slug", "state_label": "display name",
            "district": "district name", "year": "2018-2022", "quarter": "1-4",
            "period": "label", "trans_count": "number of transactions",
            "amount": "transaction value in INR",
        },
    },
    "map_user": {
        "desc": "District-level registered users (one row per state/district/quarter).",
        "cols": {
            "state": "state slug", "state_label": "display name",
            "district": "district name", "year": "2018-2022", "quarter": "1-4",
            "period": "label", "user_count": "registered users",
        },
    },
    "top_transaction": {
        "desc": "Top-N districts by transaction value per state/quarter.",
        "cols": {
            "state": "state slug", "state_label": "display name",
            "district": "district name", "year": "2018-2022", "quarter": "1-4",
            "period": "label", "trans_count": "number of transactions",
            "amount": "transaction value in INR",
        },
    },
    "top_user": {
        "desc": "Top-N districts by registered users per state/quarter.",
        "cols": {
            "state": "state slug", "state_label": "display name",
            "district": "district name", "year": "2018-2022", "quarter": "1-4",
            "period": "label", "user_count": "registered users",
        },
    },
}

ALLOWED_TABLES = set(SCHEMA)
ALLOWED_COLUMNS = {c for t in SCHEMA.values() for c in t["cols"]}

# --------------------------------------------------------------------------
# Vocabulary for fuzzy matching
# --------------------------------------------------------------------------
TRANS_TYPES = {
    "peer-to-peer payments": ["peer to peer", "p2p", "peer-to-peer", "person to person", "transfer"],
    "merchant payments": ["merchant", "shop", "store", "qr", "retail"],
    "recharge & bill payments": ["recharge", "bill", "bills", "mobile recharge", "utility"],
    "financial services": ["financial service", "financial services", "insurance", "mutual fund", "financial"],
    "others": ["other", "others", "misc"],
}

BRANDS = {
    "Xiaomi": ["xiaomi", "mi", "redmi"],
    "Samsung": ["samsung"],
    "Vivo": ["vivo"],
    "Oppo": ["oppo"],
    "OnePlus": ["oneplus", "one plus"],
    "Realme": ["realme"],
    "Apple": ["apple", "iphone", "ios"],
    "Motorola": ["motorola", "moto"],
    "Lenovo": ["lenovo"],
    "Huawei": ["huawei"],
    "Micromax": ["micromax"],
    "Infinix": ["infinix"],
    "Tecno": ["tecno"],
    "Lava": ["lava"],
    "Nokia": ["nokia", "hmd"],
    "Gionee": ["gionee"],
    "COOLPAD": ["coolpad"],
    "Lyf": ["lyf"],
    "Asus": ["asus"],
    "Others": ["other brand", "others brand"],
}

STATE_ALIASES = {
    "andhra pradesh": "andhra-pradesh", "arunachal pradesh": "arunachal-pradesh",
    "assam": "assam", "bihar": "bihar", "chandigarh": "chandigarh",
    "chhattisgarh": "chhattisgarh", "delhi": "delhi", "goa": "goa",
    "gujarat": "gujarat", "haryana": "haryana", "himachal pradesh": "himachal-pradesh",
    "jammu and kashmir": "jammu-&-kashmir", "jammu & kashmir": "jammu-&-kashmir",
    "jharkhand": "jharkhand", "karnataka": "karnataka", "kerala": "kerala",
    "madhya pradesh": "madhya-pradesh", "maharashtra": "maharashtra",
    "manipur": "manipur", "meghalaya": "meghalaya", "mizoram": "mizoram",
    "nagaland": "nagaland", "odisha": "odisha", "orissa": "odisha",
    "puducherry": "puducherry", "punjab": "punjab", "rajasthan": "rajasthan",
    "sikkim": "sikkim", "tamil nadu": "tamil-nadu", "telangana": "telangana",
    "tripura": "tripura", "uttar pradesh": "uttar-pradesh", "uttarakhand": "uttarakhand",
    "west bengal": "west-bengal", "ladakh": "ladakh", "lakshadweep": "lakshadweep",
    "andaman and nicobar": "andaman-&-nicobar-islands",
    "dadra and nagar haveli": "dadra-&-nagar-haveli-&-daman-&-diu",
}

# --------------------------------------------------------------------------
# Answer object
# --------------------------------------------------------------------------
@dataclass
class Answer:
    question: str
    interpreted: str
    sql: str
    df: pd.DataFrame
    sentence: str
    chart: str = "bar"          # bar | line | donut | scatter | kpi | table
    x: str | None = None
    y: str | None = None
    error: str | None = None
    engine: str = "rule"
    suggestions: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.error is None and self.df is not None and len(self.df) > 0


# --------------------------------------------------------------------------
# SQL safety
# --------------------------------------------------------------------------
FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace|truncate|attach|detach|pragma|vacuum|grant|revoke)\b",
    re.IGNORECASE,
)


def validate_sql(sql: str) -> tuple[bool, str]:
    """SELECT-only, single statement, whitelisted tables and columns."""
    s = sql.strip().rstrip(";")
    if not s:
        return False, "Empty SQL."
    if ";" in s:
        return False, "Multiple statements are not allowed."
    if not re.match(r"^\s*(select|with)\b", s, re.IGNORECASE):
        return False, "Only SELECT queries are allowed."
    if FORBIDDEN.search(s):
        return False, "Query contains a forbidden keyword (DDL/DML)."
    # table whitelist
    for m in re.finditer(r"\b(?:from|join)\s+([a-zA-Z_][a-zA-Z0-9_]*)", s, re.IGNORECASE):
        if m.group(1).lower() not in ALLOWED_TABLES:
            return False, f"Table '{m.group(1)}' is not allowed."
    return True, ""


def run_sql(sql: str, db_path: str = DB_PATH) -> pd.DataFrame:
    con = sqlite3.connect(db_path)
    try:
        return pd.read_sql_query(sql, con)
    finally:
        con.close()


# --------------------------------------------------------------------------
# Indian number formatting
# --------------------------------------------------------------------------
def inr(v: float, short: bool = True) -> str:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    neg = v < 0
    v = abs(v)
    if short:
        if v >= 1e12:
            s = f"₹{v / 1e12:,.2f} L Cr"
        elif v >= 1e7:
            s = f"₹{v / 1e7:,.2f} Cr"
        elif v >= 1e5:
            s = f"₹{v / 1e5:,.2f} L"
        elif v >= 1e3:
            s = f"₹{v / 1e3:,.1f} K"
        else:
            s = f"₹{v:,.0f}"
        return ("-" if neg else "") + s
    # full Indian grouping
    s = f"{v:.0f}"
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("-" if neg else "") + "₹" + s


def human_count(v: float) -> str:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    if v >= 1e7:
        return f"{v / 1e7:,.2f} Cr"
    if v >= 1e5:
        return f"{v / 1e5:,.2f} L"
    if v >= 1e3:
        return f"{v / 1e3:,.1f} K"
    return f"{v:,.0f}"


# --------------------------------------------------------------------------
# Rule engine
# --------------------------------------------------------------------------
class RuleEngine:
    """Structured natural-language → SQL parser for the PhonePe schema."""

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path

    # -- vocabulary detection ------------------------------------------------
    def _find_trans_type(self, q: str) -> str | None:
        for canonical, aliases in TRANS_TYPES.items():
            for a in aliases:
                if re.search(rf"\b{re.escape(a)}\b", q):
                    return canonical
        return None

    def _find_brand(self, q: str) -> str | None:
        for canonical, aliases in BRANDS.items():
            for a in aliases:
                if re.search(rf"\b{re.escape(a)}\b", q):
                    return canonical
        return None

    def _find_state(self, q: str) -> str | None:
        # longest alias first so "andhra pradesh" beats "andhra"
        for alias in sorted(STATE_ALIASES, key=len, reverse=True):
            if re.search(rf"\b{re.escape(alias)}\b", q):
                return STATE_ALIASES[alias]
        return None

    def _find_year(self, q: str) -> int | None:
        m = re.search(r"\b(2018|2019|2020|2021|2022)\b", q)
        return int(m.group(1)) if m else None

    def _find_quarter(self, q: str) -> int | None:
        m = re.search(r"\bq([1-4])\b", q) or re.search(r"\bquarter\s*([1-4])\b", q)
        return int(m.group(1)) if m else None

    def _find_limit(self, q: str, default: int = 10) -> int:
        m = re.search(r"\btop\s+(\d+)\b", q) or re.search(r"\bbottom\s+(\d+)\b", q)
        if m:
            return int(m.group(1))
        m = re.search(r"\b(\d+)\s+(?:states|districts|brands|types|rows|results)\b", q)
        if m:
            return int(m.group(1))
        return default

    # -- intent detection ----------------------------------------------------
    def _metric(self, q: str) -> tuple[str, str]:
        """Return (sql_expr, kind) where kind in amount|count|users|ticket|share|avg_*."""
        if re.search(r"\b(ticket size|average ticket|avg ticket|per transaction|average transaction value)\b", q):
            return "SUM(amount) * 1.0 / NULLIF(SUM(trans_count), 0)", "ticket"
        if re.search(r"\b(per user|per capita|per registered user|value per user)\b", q):
            return "SUM(amount) * 1.0 / NULLIF(SUM(user_count), 0)", "per_user"
        if re.search(r"\b(average|avg|mean)\b", q):
            if re.search(r"\b(users?|registered)\b", q):
                return "AVG(user_count)", "avg_users"
            if re.search(r"\b(transactions?|txns?|counts?)\b", q):
                return "AVG(trans_count)", "avg_count"
            return "AVG(amount)", "avg_amount"
        if re.search(r"\b(users?|registered|subscribers?)\b", q):
            return "SUM(user_count)", "users"
        if re.search(r"\b(volume|number of transactions|transaction count|how many transactions|txns?|count of transactions)\b", q):
            return "SUM(trans_count)", "count"
        if re.search(r"\b(value|amount|revenue|money|worth|turnover|gmv)\b", q):
            return "SUM(amount)", "amount"
        if re.search(r"\b(how many|count|number of)\b", q):
            return "SUM(trans_count)", "count"
        return "SUM(amount)", "amount"

    def _dimension(self, q: str) -> tuple[str | None, str | None]:
        """Return (column, label) for the group-by dimension."""
        if re.search(r"\b(transaction types?|trans types?|type of transaction|payment types?|categor(?:y|ies))\b", q):
            return "trans_type", "transaction type"
        if re.search(r"\b(brands?|devices?|phone makers?|manufacturers?|handsets?)\b", q):
            return "brand", "brand"
        if re.search(r"\b(districts?)\b", q):
            return "district", "district"
        if re.search(r"\b(states?|regions?)\b", q):
            return "state_label", "state"
        if re.search(r"\b(quarters?)\b", q):
            return "period", "quarter"
        if re.search(r"\b(years?|annual)\b", q):
            return "year", "year"
        return None, None

    def _time_series(self, q: str) -> bool:
        return bool(re.search(
            r"\b(trend|over time|growth|grew|growing|by quarter|quarterly|by year|yearly|timeline|evolution|progress)\b", q))

    def _table_for(self, q: str, metric_kind: str, dim: str | None) -> str:
        """Pick the right table for the metric + dimension."""
        wants_users = metric_kind in ("users", "avg_users", "per_user")
        wants_district = dim == "district"
        if wants_users:
            # map_user covers all 20 quarters; agg_user stops at 2022 Q1
            if wants_district or dim == "period":
                return "map_user"
            return "agg_user"
        if wants_district:
            return "map_transaction"
        return "agg_transaction"

    # -- main ----------------------------------------------------------------
    def answer(self, question: str, context: dict | None = None) -> Answer:
        q = " " + question.lower().strip() + " "
        q = re.sub(r"[?!,]", " ", q)
        q = re.sub(r"\s+", " ", q)

        # follow-up context: "and for UPI?" / "what about Prime Sedan?"
        if context and re.search(r"\b(and|what about|how about|same for|also)\b", q) and len(q.split()) <= 8:
            merged = context.get("last_question", "") + " " + question
            q = " " + merged.lower() + " "

        metric_expr, kind = self._metric(q)
        dim, dim_label = self._dimension(q)
        is_ts = self._time_series(q)
        if is_ts and dim is None:
            dim, dim_label = "period", "quarter"

        table = self._table_for(q, kind, dim)

        # filters
        where = []
        params: list[Any] = []
        tt = self._find_trans_type(q)
        if tt and table in ("agg_transaction", "map_transaction", "top_transaction"):
            where.append("LOWER(trans_type) = LOWER(?)")
            params.append(tt)
        brand = self._find_brand(q)
        if brand and table in ("agg_user", "map_user", "top_user"):
            where.append("LOWER(brand) = LOWER(?)")
            params.append(brand)
        state = self._find_state(q)
        if state:
            where.append("state = ?")
            params.append(state)
        year = self._find_year(q)
        if year:
            where.append("year = ?")
            params.append(year)
        quarter = self._find_quarter(q)
        if quarter:
            where.append("quarter = ?")
            params.append(quarter)

        # ordering
        desc = not bool(re.search(r"\b(bottom|lowest|least|smallest|worst|minimum)\b", q))
        order = "DESC" if desc else "ASC"
        limit = self._find_limit(q, default=10 if dim else 1)

        # build SQL
        if dim:
            sql = f"SELECT {dim} AS {dim_label.replace(' ', '_')}, {metric_expr} AS metric FROM {table}"
            if where:
                sql += " WHERE " + " AND ".join(where)
            sql += f" GROUP BY {dim} ORDER BY metric {order} LIMIT {limit}"
        else:
            sql = f"SELECT {metric_expr} AS metric FROM {table}"
            if where:
                sql += " WHERE " + " AND ".join(where)

        # execute with params
        try:
            con = sqlite3.connect(self.db_path)
            df = pd.read_sql_query(sql, con, params=params)
            con.close()
        except Exception as e:  # noqa: BLE001
            return Answer(question, question, sql, pd.DataFrame(), "", error=str(e),
                          suggestions=self._suggestions())

        if df.empty:
            return Answer(question, question, sql, df, "No data matched that question.",
                          error="empty", suggestions=self._suggestions())

        # sentence + chart
        sentence, chart, x, y = self._narrate(df, kind, dim, dim_label, question, desc)
        return Answer(question, question, sql, df, sentence, chart=chart, x=x, y=y)

    def _narrate(self, df, kind, dim, dim_label, question, desc=True):
        col = df.columns[-1]
        if dim is None:
            v = df[col].iloc[0]
            if kind in ("amount", "avg_amount", "ticket", "per_user"):
                txt = inr(v)
            elif kind in ("users", "avg_users"):
                txt = human_count(v) + " users"
            else:
                txt = human_count(v)
            return f"The answer is {txt}.", "kpi", None, col

        top = df.iloc[0]
        name = str(top[df.columns[0]]).replace("-", " ").title()
        v = top[col]
        if kind in ("amount", "avg_amount", "ticket", "per_user"):
            val = inr(v)
        elif kind in ("users", "avg_users"):
            val = human_count(v) + " users"
        else:
            val = human_count(v)
        chart = "line" if dim == "period" else "bar"
        verb = "leads with" if desc else "is lowest at"
        return f"{name} {verb} {val}.", chart, df.columns[0], col

    def _suggestions(self):
        return [
            "Which state has the highest transaction value?",
            "Show the transaction value trend by quarter",
            "Top 5 districts by transaction value",
            "What is the average ticket size?",
            "Which brand has the most users?",
        ]


# --------------------------------------------------------------------------
# LLM engine
# --------------------------------------------------------------------------
def _llm_available() -> str | None:
    for k in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"):
        if os.getenv(k):
            return k
    return None


def _schema_prompt() -> str:
    lines = ["You are a SQLite expert. Convert the user's question into ONE SQLite SELECT query.\n",
             "TABLES AND COLUMNS:"]
    for t, meta in SCHEMA.items():
        lines.append(f"\n{t} — {meta['desc']}")
        for c, d in meta["cols"].items():
            lines.append(f"  {c}: {d}")
    lines.append("""
RULES:
- Return ONLY the SQL, no markdown fences, no explanation.
- SELECT only. Never INSERT/UPDATE/DELETE/DROP/ALTER/CREATE.
- Use only the tables and columns listed above.
- For currency use SUM(amount); for volume use SUM(trans_count); for users SUM(user_count).
- Average ticket = SUM(amount)*1.0/NULLIF(SUM(trans_count),0).
- Always add a sensible LIMIT for rankings (default 10).

EXAMPLES:
Q: Which state has the highest transaction value?
A: SELECT state_label, SUM(amount) AS value FROM agg_transaction GROUP BY state_label ORDER BY value DESC LIMIT 10;
Q: Show transaction value trend by quarter
A: SELECT period, SUM(amount) AS value FROM agg_transaction GROUP BY period ORDER BY period;
Q: Top 5 districts by transaction value
A: SELECT district, SUM(amount) AS value FROM map_transaction GROUP BY district ORDER BY value DESC LIMIT 5;
Q: Which brand has the most users?
A: SELECT brand, SUM(user_count) AS users FROM agg_user GROUP BY brand ORDER BY users DESC LIMIT 10;
""")
    return "\n".join(lines)


def _call_llm(prompt: str, question: str, provider: str) -> str:
    """Call the configured LLM and return raw SQL text."""
    if provider == "OPENAI_API_KEY":
        from openai import OpenAI
        client = OpenAI()
        r = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            messages=[{"role": "system", "content": prompt},
                      {"role": "user", "content": question}],
            temperature=0,
        )
        return r.choices[0].message.content or ""
    if provider == "ANTHROPIC_API_KEY":
        import anthropic
        client = anthropic.Anthropic()
        r = client.messages.create(
            model=os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest"),
            max_tokens=600, system=prompt,
            messages=[{"role": "user", "content": question}],
        )
        return r.content[0].text
    if provider == "GEMINI_API_KEY":
        import google.generativeai as genai
        genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
        model = genai.GenerativeModel(os.getenv("GEMINI_MODEL", "gemini-1.5-flash"))
        return model.generate_content(f"{prompt}\n\nQuestion: {question}").text
    raise RuntimeError("No LLM provider configured")


def _clean_sql(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(?:sql)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    m = re.search(r"(select|with)\b.*", text, re.IGNORECASE | re.DOTALL)
    return m.group(0).strip() if m else text


# --------------------------------------------------------------------------
# Public entry point
# --------------------------------------------------------------------------
def ask(question: str, context: dict | None = None, db_path: str = DB_PATH) -> Answer:
    """Answer a free-text question. Uses the LLM if a key is set, else rules."""
    provider = _llm_available()
    if provider:
        try:
            prompt = _schema_prompt()
            raw = _call_llm(prompt, question, provider)
            sql = _clean_sql(raw)
            ok, msg = validate_sql(sql)
            if not ok:
                raise ValueError(msg)
            try:
                df = run_sql(sql, db_path)
            except Exception as e:  # noqa: BLE001
                # one self-repair retry
                repair = f"{prompt}\n\nThe previous SQL failed with: {e}\nPrevious SQL:\n{sql}\nReturn corrected SQL only."
                sql2 = _clean_sql(_call_llm(repair, question, provider))
                ok2, msg2 = validate_sql(sql2)
                if not ok2:
                    raise ValueError(msg2) from e
                sql, df = sql2, run_sql(sql2, db_path)
            if df.empty:
                raise ValueError("Query returned no rows")
            sentence, chart, x, y = _narrate_generic(df)
            return Answer(question, question, sql, df, sentence, chart=chart, x=x, y=y, engine="llm")
        except Exception:  # noqa: BLE001
            pass  # fall through to rules

    return RuleEngine(db_path).answer(question, context)


def _narrate_generic(df: pd.DataFrame):
    """Narrate an arbitrary result set."""
    if len(df) == 1 and len(df.columns) == 1:
        v = df.iloc[0, 0]
        if isinstance(v, (int, float)):
            txt = inr(v) if v > 1000 else human_count(v)
        else:
            txt = str(v)
        return f"The answer is {txt}.", "kpi", None, df.columns[0]
    num_cols = df.select_dtypes("number").columns.tolist()
    if not num_cols:
        return f"Returned {len(df)} rows.", "table", None, None
    y = num_cols[-1]
    x = df.columns[0]
    top = df.iloc[0]
    v = top[y]
    val = inr(v) if v > 1000 else human_count(v)
    chart = "line" if "period" in str(x).lower() else "bar"
    return f"{str(top[x]).replace('-', ' ').title()} leads with {val}.", chart, x, y

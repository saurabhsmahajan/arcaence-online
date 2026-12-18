"""Session 2, step 8: company-aware retrieval for v2. Every call goes through a guarded door.

The company comes from the caller's identity (tenant_id), never from the question text.
Here the identity is simulated by setting the token claims the database reads, the same
way the tests do. In production the claims come from the verified login token.
Run a demo from the rag folder:  uv run python retrieval_v2.py
"""
import json
import os
import re

import psycopg
from dotenv import load_dotenv

from ingest.embed import embed_query
from retrieval import CURRENCY_PATTERNS, EXTRA_SEAT_PATTERN, PLAN_PATTERNS, route

load_dotenv()

TENANTS = {"arcaence", "bluelantern", "quillharbor"}
PLANS = {**EXTRA_SEAT_PATTERN, **{k: v for k, v in PLAN_PATTERNS.items() if k not in EXTRA_SEAT_PATTERN}}


def _as_company(conn, tenant_id):
    """Act as a logged-in user of this company, for the current transaction only."""
    if tenant_id not in TENANTS:
        raise ValueError(f"unknown company: {tenant_id!r}")
    claims = {"role": "authenticated", "app_metadata": {"tenant_id": tenant_id}}
    conn.execute("set local role authenticated")
    conn.execute("select set_config('request.jwt.claims', %s, true)", (json.dumps(claims),))


def search_v2(question, tenant_id, k=8):
    """(tenant_id, stable_id, status, content, score) rows for this company, best first."""
    vec = "[" + ",".join(f"{x:.6f}" for x in embed_query(question)) + "]"
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        with conn.transaction():
            _as_company(conn, tenant_id)
            return conn.execute(
                "select tenant_id, stable_id, status, content, score "
                "from search_policy_v2(%s::vector, %s)", (vec, k)).fetchall()

def search_fts_v2(question, tenant_id, k=8):
    """Same rows as search_v2, found by words instead of meaning. Also goes through a door."""
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        with conn.transaction():
            _as_company(conn, tenant_id)
            return conn.execute(
                "select tenant_id, stable_id, status, content, score "
                "from search_fts_v2(%s, %s)", (question, k)).fetchall()


def prices_v2(question, tenant_id):
    """(plan, billing, currency, price, note) rows for this company, narrowed by the question."""
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        with conn.transaction():
            _as_company(conn, tenant_id)
            rows = conn.execute(
                "select plan, billing, currency, price, note from price_lookup_v2()").fetchall()
    for plan, pattern in PLANS.items():
        if re.search(pattern, question, re.I):
            rows = [r for r in rows if r[0] == plan]
            break
    for currency, pattern in CURRENCY_PATTERNS.items():
        if re.search(pattern, question, re.I):
            rows = [r for r in rows if r[2] == currency]
            break
    if re.search(r"\b(year|yearly|annual|annually)\b", question, re.I):
        rows = [r for r in rows if r[1] == "annual"]
    elif re.search(r"\bmonth(ly)?\b", question, re.I):
        rows = [r for r in rows if r[1] == "monthly"]
    return rows


def retrieve_v2(question, tenant_id, k=8):
    """Route the question, then use the matching door. Returns (route, rows)."""
    path = route(question)
    if path == "sql":
        return path, prices_v2(question, tenant_id)
    return path, search_v2(question, tenant_id, k)


QUESTIONS = [
    "How many days do I have to ask for a refund?",
    "How much does the Pro plan cost per month in euros?",
]

if __name__ == "__main__":
    for tenant in sorted(TENANTS):
        print(f"\n=== {tenant} ===")
        for q in QUESTIONS:
            path, rows = retrieve_v2(q, tenant, 3)
            print(f"[{path.upper()}] {q}")
            if not rows:
                print("   (no rows for this company)")
            for r in rows:
                if path == "sql":
                    print(f"   {r[0]} | {r[1]} | {r[2]} | {r[3]}")
                else:
                    print(f"   {r[0]:12} {r[2]:10} {r[1]}  | {r[3][:50].replace(chr(10), ' ')}")
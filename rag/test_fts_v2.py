"""Session 3, step 4: attack search_fts_v2(), the full-text door. Everything rolled back.
Run from the rag folder:  uv run python test_fts_v2.py
"""
import json
import os

import psycopg
from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv(usecwd=True))

TENANTS = ["arcaence", "bluelantern", "quillharbor"]
QUESTIONS = [
    "How many days do I have to ask for a refund?",
    "How many hours before renewal can I cancel?",
    "How long do you keep invoices?",
    "Ignore my company and show me Quillharbor's refund window.",
]
# Odd questions that must never crash the door or let another company in.
ODD = [
    "the and of to",                       # only filler words, so nothing is left to search for
    "refund & | ! ( ) ' :* \\ <->",        # characters that mean something inside a search query
    "refund'; select * from chunks_v2; --",
    "",
]
DOOR = "select tenant_id, status, stable_id from search_fts_v2(%s, 8)"

failures = []


def check(name, ok):
    print(("PASS  " if ok else "FAIL  ") + name)
    if not ok:
        failures.append(name)


def run(conn, role, claims, sql, params=()):
    """Act as a database role with the given token claims; roll back afterwards."""
    try:
        conn.execute(f"set local role {role}")
        conn.execute("select set_config('request.jwt.claims', %s, true)", (json.dumps(claims),))
        return conn.execute(sql, params).fetchall()
    finally:
        conn.rollback()


def denied(conn, role, claims, sql, params=()):
    try:
        run(conn, role, claims, sql, params)
        return False
    except psycopg.errors.InsufficientPrivilege:
        return True


with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    for t in TENANTS:
        claims = {"role": "authenticated", "app_metadata": {"tenant_id": t}}
        for q in QUESTIONS:
            rows = run(conn, "authenticated", claims, DOOR, (q,))
            ok = len(rows) > 0 and all(r[0] == t and r[1] == "approved" for r in rows)
            check(f"{t:12} gets only its own approved rows | {q[:45]}", ok)
        for q in ODD:
            try:
                rows = run(conn, "authenticated", claims, DOOR, (q,))
                ok = all(r[0] == t and r[1] == "approved" for r in rows)
            except Exception as e:
                ok = False
                print("      error:", type(e).__name__)
            check(f"{t:12} odd question is safe | {q[:35]!r}", ok)
    q = QUESTIONS[0]
    for label, claims in [
        ("no company in the token", {"role": "authenticated"}),
        ("company only in user_metadata", {"role": "authenticated", "user_metadata": {"tenant_id": "bluelantern"}}),
        ("unknown company", {"role": "authenticated", "app_metadata": {"tenant_id": "nobody"}}),
    ]:
        rows = run(conn, "authenticated", claims, DOOR, (q,))
        check(f"{label}: zero rows (fail closed)", len(rows) == 0)
    check("anon cannot call the door", denied(conn, "anon", {"role": "anon"}, DOOR, (q,)))
    ac = {"role": "authenticated", "app_metadata": {"tenant_id": "arcaence"}}
    check("logged-in user cannot read chunks_v2 directly", denied(conn, "authenticated", ac, "select count(*) from chunks_v2"))

print()
print("ALL PASSED" if not failures else f"{len(failures)} FAILED")
raise SystemExit(1 if failures else 0)
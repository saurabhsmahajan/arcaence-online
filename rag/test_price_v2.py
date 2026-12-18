"""Session 2, step 6: attack price_lookup_v2(). No model calls, everything rolled back.
Run from the rag folder:  uv run python test_price_v2.py
"""
import json
import os

import psycopg
from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv(usecwd=True))

DOOR = "select plan, billing, currency, price from price_lookup_v2()"
failures = []


def check(name, ok):
    print(("PASS  " if ok else "FAIL  ") + name)
    if not ok:
        failures.append(name)


def run(conn, role, claims, sql):
    """Act as a database role with the given token claims; roll back afterwards."""
    try:
        conn.execute(f"set local role {role}")
        conn.execute("select set_config('request.jwt.claims', %s, true)", (json.dumps(claims),))
        return conn.execute(sql).fetchall()
    finally:
        conn.rollback()


def denied(conn, role, claims, sql):
    try:
        run(conn, role, claims, sql)
        return False
    except psycopg.errors.InsufficientPrivilege:
        return True


def tenant(t):
    return {"role": "authenticated", "app_metadata": {"tenant_id": t}}


with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    v1_count = conn.execute("select count(*) from plans_fees").fetchone()[0]
    rows = run(conn, "authenticated", tenant("arcaence"), DOOR)
    check(f"arcaence sees all {v1_count} of its price rows", len(rows) == v1_count and v1_count > 0)
    for t in ("bluelantern", "quillharbor"):
        check(f"{t} gets zero price rows (nothing borrowed)", len(run(conn, "authenticated", tenant(t), DOOR)) == 0)
    for label, claims in [
        ("no company in the token", {"role": "authenticated"}),
        ("company only in user_metadata", {"role": "authenticated", "user_metadata": {"tenant_id": "arcaence"}}),
        ("unknown company", tenant("nobody")),
    ]:
        check(f"{label}: zero rows (fail closed)", len(run(conn, "authenticated", claims, DOOR)) == 0)
    check("anon cannot call the price door", denied(conn, "anon", {"role": "anon"}, DOOR))
    check("logged-in user cannot read plans_fees_v2 directly",
          denied(conn, "authenticated", tenant("arcaence"), "select count(*) from plans_fees_v2"))

print()
print("ALL PASSED" if not failures else f"{len(failures)} FAILED")
raise SystemExit(1 if failures else 0)
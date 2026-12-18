"""Session 3, step 7: attack company_chunks_v2(), the door that lists a company's own clauses.
Everything rolled back.  Run from the rag folder:  uv run python test_chunks_door_v2.py
"""
import json
import os

import psycopg
from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv(usecwd=True))

TENANTS = ["arcaence", "bluelantern", "quillharbor"]
DOOR = "select tenant_id, stable_id from company_chunks_v2()"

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
    everything = conn.execute(
        "select tenant_id, count(*) from chunks_v2 c join documents_v2 d "
        "using (tenant_id, doc_id) where d.status = 'approved' group by 1").fetchall()
    approved = dict(everything)
    for t in TENANTS:
        claims = {"role": "authenticated", "app_metadata": {"tenant_id": t}}
        rows = run(conn, "authenticated", claims, DOOR)
        check(f"{t:12} gets only its own rows", len(rows) > 0 and all(r[0] == t for r in rows))
        check(f"{t:12} gets all of its approved clauses ({len(rows)})", len(rows) == approved.get(t))
    for label, claims in [
        ("no company in the token", {"role": "authenticated"}),
        ("company only in user_metadata", {"role": "authenticated", "user_metadata": {"tenant_id": "bluelantern"}}),
        ("unknown company", {"role": "authenticated", "app_metadata": {"tenant_id": "nobody"}}),
    ]:
        rows = run(conn, "authenticated", claims, DOOR)
        check(f"{label}: zero rows (fail closed)", len(rows) == 0)
    check("anon cannot call the door", denied(conn, "anon", {"role": "anon"}, DOOR))
    ac = {"role": "authenticated", "app_metadata": {"tenant_id": "arcaence"}}
    check("logged-in user cannot read chunks_v2 directly", denied(conn, "authenticated", ac, "select count(*) from chunks_v2"))

print()
print("ALL PASSED" if not failures else f"{len(failures)} FAILED")
raise SystemExit(1 if failures else 0)
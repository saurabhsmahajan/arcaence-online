"""Session 2, step 1: show the leak. Searches chunks_v2 with NO company filter."""
import os

import psycopg
from dotenv import load_dotenv

from ingest.embed import embed_query

load_dotenv()

QUESTIONS = [
    "How many days do I have to ask for a refund?",
    "How many hours before renewal can I cancel?",
    "How long do you keep invoices?",
]

SQL = (
    "select c.tenant_id, c.stable_id, d.status, left(c.content, 70) "
    "from chunks_v2 c join documents_v2 d using (tenant_id, doc_id) "
    "order by c.embedding <=> %s::vector limit 5"
)

with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    for q in QUESTIONS:
        vec = "[" + ",".join(f"{x:.6f}" for x in embed_query(q)) + "]"
        rows = conn.execute(SQL, (vec,)).fetchall()
        print(f"\n{q}")
        for r in rows:
            print(f"  {r[0]:12} {r[2]:10} {r[1]}  | {r[3].replace(chr(10), ' ')}")
        print(f"  companies in top 5: {sorted({r[0] for r in rows})}")
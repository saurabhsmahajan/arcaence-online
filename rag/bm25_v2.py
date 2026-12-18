"""Session 3, step 8: BM25 search for v2. Pure Python, built only from a company's own clauses.

The clauses come through the guarded door company_chunks_v2(), so each company gets its own
index and its word-rarity scores are counted from its own text only.
Run a demo from the rag folder:  uv run python bm25_v2.py
"""
import os
import re

import psycopg
import snowballstemmer
from dotenv import load_dotenv
from rank_bm25 import BM25Okapi

from retrieval_v2 import _as_company

load_dotenv()

STEM = snowballstemmer.stemmer("english").stemWord  # the same word-trimming Postgres uses
STOP = set("""a an and are as at be been but by can could did do does for from had has have how i if
in into is it its me my of on or our so than that the their them then there these they this to u
was we were what when where which who why will with would you your""".split())

_indexes = {}  # one BM25 index per company, built the first time that company asks


def tokens(text):
    """Lowercase words and numbers, filler removed, endings trimmed: 'refunds' becomes 'refund'."""
    return [STEM(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def _index_for(tenant_id):
    if tenant_id not in _indexes:
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            with conn.transaction():
                _as_company(conn, tenant_id)
                rows = conn.execute("select stable_id, search_text from company_chunks_v2()").fetchall()
        ids = [r[0] for r in rows]
        _indexes[tenant_id] = (ids, BM25Okapi([tokens(r[1]) for r in rows]))
    return _indexes[tenant_id]


def search_bm25_v2(question, tenant_id, k=8):
    """(tenant_id, stable_id, score) rows for this company, best first."""
    ids, index = _index_for(tenant_id)
    words = tokens(question)
    if not words:
        return []
    scores = index.get_scores(words)
    best = sorted(range(len(ids)), key=lambda i: -scores[i])[:k]
    return [(tenant_id, ids[i], float(scores[i])) for i in best if scores[i] > 0]


if __name__ == "__main__":
    for tenant in ("arcaence", "bluelantern", "quillharbor"):
        print(f"\n=== {tenant} ===")
        for r in search_bm25_v2("How many days do I have to ask for a refund?", tenant, 3):
            print(f"   {r[1]:40} {r[2]:.2f}")
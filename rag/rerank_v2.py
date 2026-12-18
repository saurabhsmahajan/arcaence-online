"""Session 4, step 3: rerank a pool of 50 candidates with a local cross-encoder.

A cross-encoder reads the question and one clause together and scores how well the clause
answers the question. It is slower than search, so it only sees the 50 best candidates of the
fused search. We compare quality (right clause in the top 5 and top 8) and delay (milliseconds).
The first run downloads each small model once.
Run from the rag folder:  uv run python rerank_v2.py
"""
import os
import time

import psycopg
from dotenv import load_dotenv
from fastembed.rerank.cross_encoder import TextCrossEncoder

from eval_search_v2 import TOP, judge, load_questions
from fusion_v2 import POOL, cached, fuse
from retrieval_v2 import _as_company

load_dotenv()

MODELS = [
    "Xenova/ms-marco-MiniLM-L-6-v2",     # smallest, about 80 MB
    "jinaai/jina-reranker-v1-turbo-en",  # a bit bigger, about 150 MB
]
_texts = {}


def clause_texts(tenant):
    """stable_id -> the clause text the searches used, only for this company, through the door."""
    if tenant not in _texts:
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            with conn.transaction():
                _as_company(conn, tenant)
                _texts[tenant] = dict(conn.execute("select stable_id, search_text from company_chunks_v2()").fetchall())
    return _texts[tenant]


def reranker(pool_search, model_name):
    """A search method: take the pool, let the cross-encoder reorder it, return clause IDs."""
    scorer = TextCrossEncoder(model_name)
    list(scorer.rerank("warm up", ["warm up the model before timing starts"]))
    seconds = []

    def method(question, tenant):
        pool = pool_search(question, tenant)[:POOL]
        texts = clause_texts(tenant)
        start = time.perf_counter()
        scores = list(scorer.rerank(question, [texts[sid] for sid in pool]))
        seconds.append(time.perf_counter() - start)
        return [pool[i] for i in sorted(range(len(pool)), key=lambda i: -scores[i])]

    method.seconds = seconds
    return method


def summary(name, method):
    questions = load_questions()
    results = [(q, judge(method(q["question"], q["asker_tenant"])[:TOP], q["right"], q["traps"])) for q in questions]

    def found(r, n):
        return all(v is not None and v <= n for v in r["ranks"].values())

    top5 = [q["id"] for q, r in results if found(r, 5)]
    top8 = [q["id"] for q, r in results if found(r, 8)]
    multi = [(q, r) for q, r in results if q["type"] == "multi"]
    score = sum(r["score"] for _, r in results) / len(results)
    traps = sum(r["trap_above"] for _, r in results)
    ms = getattr(method, "seconds", None)
    delay = f"  rerank delay: {1000 * sum(ms) / len(ms):.0f} ms per question (slowest {1000 * max(ms):.0f})" if ms else ""
    print(f"\n{name}\n  top 5: {len(top5)}/{len(results)}   top 8: {len(top8)}/{len(results)}   "
          f"average score: {score:.2f}   wrong look-alike ranked higher: {traps}\n"
          f"  multi-clause questions: top 5 {sum(found(r, 5) for _, r in multi)}/{len(multi)}, "
          f"top 8 {sum(found(r, 8) for _, r in multi)}/{len(multi)}{delay}")
    print("  missed in top 5: " + " ".join(q["id"] for q, r in results if not found(r, 5)))
    print("  missed in top 8: " + " ".join(q["id"] for q, r in results if not found(r, 8)))


if __name__ == "__main__":
    from bm25_v2 import search_bm25_v2
    from retrieval_v2 import search_fts_v2, search_v2

    vector = cached(lambda q, t: [r[1] for r in search_v2(q, t, k=POOL)])
    fulltext = cached(lambda q, t: [r[1] for r in search_fts_v2(q, t, k=POOL)])
    bm25 = cached(lambda q, t: [r[1] for r in search_bm25_v2(q, t, k=POOL)])
    pool = cached(fuse(vector, fulltext, bm25))

    # Can the reranker even reach every needed clause? The pool is the fused list cut to 50.
    questions = load_questions()
    inside = sum(all(s in pool(q["question"], q["asker_tenant"])[:POOL] for s in q["right"]) for q in questions)
    print(f"Every needed clause is inside the fused top {POOL} pool for {inside}/{len(questions)} questions.")

    summary("vector alone", vector)
    summary("fusion: vector + BM25", fuse(vector, bm25))
    summary("fusion: all three (this is the pool)", pool)
    for model in MODELS:
        summary(f"rerank the pool with {model}", reranker(pool, model))
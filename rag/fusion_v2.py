"""Session 4, step 2: rank fusion. Join the ranked lists of several searches into one.

Reciprocal rank fusion ignores scores (they are on different scales) and uses only positions:
a clause earns 1 / (60 + position) from every list it appears in, and the points are added.
Run from the rag folder:  uv run python fusion_v2.py
"""
from collections import defaultdict

from eval_search_v2 import TOP, compare, run

POOL = 50   # how many results each search contributes
RRF_K = 60  # the usual constant; it softens the gap between 1st and 2nd place


def rrf(lists, k=RRF_K):
    """One ranked list of clause IDs from several ranked lists of clause IDs."""
    points = defaultdict(float)
    for ranked in lists:
        for position, sid in enumerate(ranked, start=1):
            points[sid] += 1 / (k + position)
    return sorted(points, key=lambda sid: -points[sid])


def cached(fn):
    """Each search runs once per question, however many fusions reuse its list."""
    memory = {}

    def wrapper(question, tenant):
        key = (question, tenant)
        if key not in memory:
            memory[key] = fn(question, tenant)
        return memory[key]
    return wrapper


def fuse(*searches):
    return lambda question, tenant: rrf([s(question, tenant) for s in searches])


if __name__ == "__main__":
    from bm25_v2 import search_bm25_v2
    from retrieval_v2 import search_fts_v2, search_v2

    vector = cached(lambda q, t: [r[1] for r in search_v2(q, t, k=POOL)])
    fulltext = cached(lambda q, t: [r[1] for r in search_fts_v2(q, t, k=POOL)])
    bm25 = cached(lambda q, t: [r[1] for r in search_bm25_v2(q, t, k=POOL)])

    v = run("vector alone", vector)
    vf = run("fusion: vector + full-text", fuse(vector, fulltext))
    vb = run("fusion: vector + BM25", fuse(vector, bm25))
    vfb = run("fusion: vector + full-text + BM25", fuse(vector, fulltext, bm25))
    compare("vector alone", v, "all three fused", vfb)
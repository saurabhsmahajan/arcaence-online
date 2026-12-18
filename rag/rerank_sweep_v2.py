"""Session 4, step 4: the quality-against-delay curve for reranking.

Same cross-encoder, different pool sizes (how many candidates it reads per question), plus one
blend: fuse the reranker's order with the search's own order, so the reranker adds its opinion
without overruling the search. Run from the rag folder:  uv run python rerank_sweep_v2.py
"""
import time

from fastembed.rerank.cross_encoder import TextCrossEncoder

from fusion_v2 import POOL, cached, fuse, rrf
from rerank_v2 import clause_texts, summary

MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"


def reranker(pool_search, scorer, size, blend=False):
    seconds = []

    def method(question, tenant):
        pool = pool_search(question, tenant)[:size]
        texts = clause_texts(tenant)
        start = time.perf_counter()
        scores = list(scorer.rerank(question, [texts[sid] for sid in pool]))
        seconds.append(time.perf_counter() - start)
        reranked = [pool[i] for i in sorted(range(len(pool)), key=lambda i: -scores[i])]
        return rrf([pool, reranked]) if blend else reranked

    method.seconds = seconds
    return method


if __name__ == "__main__":
    from bm25_v2 import search_bm25_v2
    from retrieval_v2 import search_fts_v2, search_v2

    vector = cached(lambda q, t: [r[1] for r in search_v2(q, t, k=POOL)])
    fulltext = cached(lambda q, t: [r[1] for r in search_fts_v2(q, t, k=POOL)])
    bm25 = cached(lambda q, t: [r[1] for r in search_bm25_v2(q, t, k=POOL)])
    pool = cached(fuse(vector, fulltext, bm25))

    scorer = TextCrossEncoder(MODEL)
    list(scorer.rerank("warm up", ["warm up the model before timing starts"]))

    summary("no reranker: the fused list as it is", pool)
    for size in (10, 20, 30, 50):
        summary(f"rerank only the best {size} candidates", reranker(pool, scorer, size))
    summary("blend: fused order and reranked order joined, 50 candidates", reranker(pool, scorer, 50, blend=True))
    summary("blend: fused order and reranked order joined, 20 candidates", reranker(pool, scorer, 20, blend=True))
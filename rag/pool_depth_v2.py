"""Session 4, step 1: how deep does the right clause sit? Is it inside a pool of 50 candidates?

Fusion and reranking can only reorder candidates that were found. So before building them we
measure that ceiling: for each question, is every needed clause somewhere in the top 50 of the
methods? Run from the rag folder:  uv run python pool_depth_v2.py
"""
from collections import defaultdict

from eval_search_v2 import load_questions

POOL = 50


def ranks(ranked, right):
    """1-based position of each needed clause in a ranked list, or None."""
    pos = {sid: i + 1 for i, sid in enumerate(ranked)}
    return {s: pos.get(s) for s in right}


def main(methods):
    questions = load_questions()
    rows = []
    for q in questions:
        lists = {name: fn(q["question"], q["asker_tenant"])[:POOL] for name, fn in methods.items()}
        pool = set().union(*lists.values())
        rows.append((q, lists, pool))

    print(f"\n=== Is every needed clause inside the top {POOL}? ===")
    for name in methods:
        ok = sum(all(r is not None for r in ranks(l[name], q["right"]).values()) for q, l, _ in rows)
        print(f"  {name:10} {ok}/{len(rows)}")
    ok_pool = [q["id"] for q, _, p in rows if all(s in p for s in q["right"])]
    print(f"  {'any of 3':10} {len(ok_pool)}/{len(rows)}  (the pool: the three top-{POOL} lists joined)")
    sizes = [len(p) for _, _, p in rows]
    print(f"  average pool size: {sum(sizes) / len(sizes):.0f} clauses; smallest {min(sizes)}, largest {max(sizes)}")

    by_type = defaultdict(lambda: [0, 0])
    for q, _, p in rows:
        by_type[q["type"]][1] += 1
        by_type[q["type"]][0] += all(s in p for s in q["right"])
    print("  pool by question type: " + ", ".join(f"{t} {a}/{b}" for t, (a, b) in by_type.items()))

    lost = [(q, l) for q, l, p in rows if not all(s in p for s in q["right"])]
    if lost:
        print("\n  Not in the pool (no reranker can fix these):")
        for q, l in lost:
            print(f"    {q['id']} {q['question'][:55]!r}")

    print("\n=== Where the needed clauses sit for the questions that no single method solved in its top 5 ===")
    for q, l, _ in rows:
        best = {}
        for s in q["right"]:
            places = [ranks(l[n], [s])[s] for n in methods]
            places = [p for p in places if p]
            best[s] = min(places) if places else None
        solo = any(all(r and r <= 5 for r in ranks(l[n], q["right"]).values()) for n in methods)
        if not solo:
            print(f"  {q['id']} best rank of each needed clause across methods: {list(best.values())}")


if __name__ == "__main__":
    from bm25_v2 import search_bm25_v2
    from retrieval_v2 import search_fts_v2, search_v2

    main({
        "vector": lambda q, t: [r[1] for r in search_v2(q, t, k=POOL)],
        "full-text": lambda q, t: [r[1] for r in search_fts_v2(q, t, k=POOL)],
        "BM25": lambda q, t: [r[1] for r in search_bm25_v2(q, t, k=POOL)],
    })
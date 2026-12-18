"""Session 3, steps 2 and 5: a measuring stick for search methods, using the 50 tuning questions.

A method is any function (question, tenant_id) -> list of stable_ids, best first.
Every method must go through a company door, so it only sees that company's clauses.
Run from the rag folder:  uv run python eval_search_v2.py
"""
import csv
from collections import defaultdict
from pathlib import Path

TUNE = Path(__file__).resolve().parent.parent / "eval" / "golden_v2" / "tune.csv"
TOP = 10  # how many results we look at per question


def load_questions():
    """The questions that have a right clause to find. 'refuse' questions have none."""
    with open(TUNE, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        if r["expected_behavior"] != "answer":
            continue
        r["right"] = [s for s in r["source_ids"].split(";") if s]
        r["traps"] = [s for s in r["trap_ids"].split(";") if s]
        out.append(r)
    return out


def judge(ranked, right, traps):
    """Score one question. ranked = stable_ids, best first."""
    pos = {sid: i + 1 for i, sid in enumerate(ranked)}
    found = [pos[s] for s in right if s in pos]
    first = min(found) if found else None
    return {
        "hit5": all(pos.get(s, 99) <= 5 for s in right),  # every right clause in the top 5
        "score": 1 / first if first else 0.0,             # 1st place = 1, 2nd = 0.5, ...
        "trap_above": any(pos[t] < (first or 99) for t in traps if t in pos),
        "ranks": {s: pos.get(s) for s in right},
    }


def run(name, method):
    questions = load_questions()
    by_type = defaultdict(list)
    hits = {}  # question id -> was the right clause in the top 5?
    misses = []
    for q in questions:
        result = judge(method(q["question"], q["asker_tenant"])[:TOP], q["right"], q["traps"])
        by_type[q["type"]].append(result)
        hits[q["id"]] = result["hit5"]
        if not result["hit5"]:
            misses.append((q, result))

    def line(label, results):
        n = len(results)
        hits = sum(r["hit5"] for r in results)
        score = sum(r["score"] for r in results) / n
        traps = sum(r["trap_above"] for r in results)
        print(f"  {label:10} right clause in top 5: {hits:2}/{n:<2}  "
              f"average score: {score:.2f}  wrong look-alike ranked higher: {traps}")

    print(f"\n=== {name} ===")
    line("ALL", [r for rs in by_type.values() for r in rs])
    for t in ("single", "multi", "lookalike", "trap", "tenant"):
        if t in by_type:
            line(t, by_type[t])
    if misses:
        print("  missed (not in top 5):")
        for q, r in misses:
            print(f"    {q['id']} {q['question'][:55]!r} ranks={list(r['ranks'].values())}")
    return hits


def compare(a_name, a_hits, b_name, b_hits):
    """Which questions does each method rescue that the other misses?"""
    both = [i for i in a_hits if a_hits[i] and b_hits[i]]
    only_a = [i for i in a_hits if a_hits[i] and not b_hits[i]]
    only_b = [i for i in a_hits if b_hits[i] and not a_hits[i]]
    neither = [i for i in a_hits if not a_hits[i] and not b_hits[i]]
    print(f"\n=== {a_name} vs {b_name} (right clause in top 5) ===")
    print(f"  both found it:        {len(both)}")
    print(f"  only {a_name}: {len(only_a)}  {' '.join(only_a)}")
    print(f"  only {b_name}: {len(only_b)}  {' '.join(only_b)}")
    print(f"  neither found it:     {len(neither)}  {' '.join(neither)}")


if __name__ == "__main__":
    from bm25_v2 import search_bm25_v2
    from retrieval_v2 import search_fts_v2, search_v2

    def vector(question, tenant):
        return [row[1] for row in search_v2(question, tenant, k=TOP)]

    def fulltext(question, tenant):
        return [row[1] for row in search_fts_v2(question, tenant, k=TOP)]

    def bm25(question, tenant):
        return [row[1] for row in search_bm25_v2(question, tenant, k=TOP)]

    v = run("vector search", vector)
    f = run("full-text search", fulltext)
    b = run("BM25 search", bm25)
    compare("vector", v, "BM25", b)
    compare("full-text", f, "BM25", b)
    anyone = [i for i in v if v[i] or f[i] or b[i]]
    print(f"\nAt least one of the three found the right clause(s): {len(anyone)}/{len(v)}")
    print("None of the three found it: " + " ".join(i for i in v if i not in anyone))
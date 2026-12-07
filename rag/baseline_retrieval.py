"""Frozen retrieval baseline for rag-v2. Search only: no Claude API calls.

Measures the live customer path (approved documents only, k=8, cross-references).
Run from the rag folder:  uv run python baseline_retrieval.py
"""
import csv
import json
import math
import os
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

import psycopg

from ingest.embed import MODEL_NAME, embed_query
from retrieval import expand_references, vector_search

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "eval" / "golden_set_core_v1_1.csv"
OUT = ROOT / "eval" / "results"
PREFIX = {"01": "tos_v3", "06": "schedule_ab_v3"}
CLAUSE = re.compile(r"(?<![\w.])[sS]?([A-Z]\.\d+|\d+\.\d+)(?![\w.])")
LIVE_K = 8  # same value as answer.py


def required(source):
    """Same parsing rule as recall.py."""
    need = []
    for seg in source.split(";"):
        m = re.match(r"\s*(\d\d)_", seg)
        if not m or m.group(1) not in PREFIX:
            continue
        body = seg.strip().split(" ", 1)[1] if " " in seg.strip() else ""
        need += [f"{PREFIX[m.group(1)]} {c}" for c in CLAUSE.findall(body)]
    return need


def label(row):
    return f"{row[0]} {row[1]}" if row[1] else row[0]


def metrics(found, need, k):
    """found: labels in rank order. need: labels that should be there."""
    seen, hits = set(), []
    for name in found[:k]:
        hits.append(1 if name in need and name not in seen else 0)
        seen.add(name)
    got = sum(hits)
    rr = next((1 / i for i, h in enumerate(hits, 1) if h), 0)
    dcg = sum(h / math.log2(i + 1) for i, h in enumerate(hits, 1))
    best = sum(1 / math.log2(i + 1) for i in range(1, min(len(need), k) + 1))
    return {"recall": got / len(need), "precision": got / k, "mrr": rr,
            "ndcg": dcg / best, "all_found": int(got == len(need))}


def percentile(values, p):
    ordered = sorted(values)
    return ordered[math.ceil(p * len(ordered) / 100) - 1]


def mean(values):
    values = list(values)
    return sum(values) / len(values)


def main():
    with open(GOLDEN, newline="", encoding="utf-8-sig") as f:
        questions = [r for r in csv.DictReader(f) if r["id"] not in ("Q29", "Q30")]
    questions = [(q, required(q["authoritative_source"])) for q in questions]
    questions = [(q, need) for q, need in questions if need]

    embed_query("warm up")  # load the model so it does not distort the first timing
    rows_out = []
    for q, need in questions:
        t0 = time.perf_counter()
        rows = vector_search(q["question"], LIVE_K, approved_only=True)
        t1 = time.perf_counter()
        expanded = expand_references(rows, approved_only=True)
        t2 = time.perf_counter()

        found = [label(r) for r in rows]
        sent = {label(r) for r in expanded}
        row = {"id": q["id"], "required": "; ".join(need), "top8": "; ".join(found)}
        for k in (5, 8):
            for name, value in metrics(found, need, k).items():
                row[f"{name}@{k}"] = round(value, 4)
        row["recall_with_xref"] = round(len(sent & set(need)) / len(need), 4)
        row["all_found_with_xref"] = int(set(need) <= sent)
        row["chunks_sent"] = len(expanded)
        row["chars_sent"] = sum(len(r[3]) for r in expanded)
        row["search_ms"] = round((t1 - t0) * 1000, 1)
        row["xref_ms"] = round((t2 - t1) * 1000, 1)
        rows_out.append(row)

    n = len(rows_out)
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        chunk_count = conn.execute("select count(*) from chunks").fetchone()[0]
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()

    summary = {
        "run_at": datetime.now().isoformat(timespec="seconds"),
        "commit": commit, "golden_set": GOLDEN.name, "questions": n,
        "embedding_model": MODEL_NAME, "k": LIVE_K, "chunks_in_index": chunk_count,
    }
    for k in (5, 8):
        for name in ("recall", "precision", "mrr", "ndcg"):
            summary[f"{name}@{k}"] = round(mean(r[f"{name}@{k}"] for r in rows_out), 3)
        summary[f"all_found@{k}"] = sum(r[f"all_found@{k}"] for r in rows_out)
    summary["recall_with_xref"] = round(mean(r["recall_with_xref"] for r in rows_out), 3)
    summary["all_found_with_xref"] = sum(r["all_found_with_xref"] for r in rows_out)
    summary["avg_chunks_sent"] = round(mean(r["chunks_sent"] for r in rows_out), 1)
    summary["avg_chars_sent"] = round(mean(r["chars_sent"] for r in rows_out))
    for stage in ("search_ms", "xref_ms"):
        for p in (50, 95):
            summary[f"{stage}_p{p}"] = percentile([r[stage] for r in rows_out], p)

    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "rag_v2_baseline_retrieval.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows_out[0]))
        writer.writeheader()
        writer.writerows(rows_out)
    (OUT / "rag_v2_baseline_retrieval.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")

    print()
    for key, value in summary.items():
        print(f"{key:22} {value}")
    missed = [r["id"] for r in rows_out if not r["all_found_with_xref"]]
    print(f"{'still missing':22} {missed or 'none'}")


if __name__ == "__main__":
    main()

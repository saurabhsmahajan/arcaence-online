"""Frozen answer baseline for rag-v2: quality, tokens, cost and time on the customer path.

It only observes. answer.py and the judge in scorer.py run unchanged.
THIS CALLS THE CLAUDE API AND COSTS MONEY.

Run from the rag folder:
  uv run python baseline_answers.py --limit 3 --runs 1 --tag smoke
  uv run python baseline_answers.py --runs 3 --tag full
"""
import argparse
import csv
import json
import math
import subprocess
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import answer
import scorer

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "eval" / "golden_set_core_v1_1.csv"
OUT = ROOT / "eval" / "results"

# US$ per million tokens (input, output), checked 7 Dec 2026.
# The Haiku price applies to prompts up to 100,000 tokens.
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.00, 10.00)}

meter = defaultdict(float)


def watch_model(client, stage):
    """Record time and tokens of every model call made through this client."""
    real = client.messages.create

    def timed(*args, **kwargs):
        start = time.perf_counter()
        reply = real(*args, **kwargs)
        meter[f"{stage}_ms"] += (time.perf_counter() - start) * 1000
        used = reply.usage
        price_in, price_out = PRICES[kwargs["model"]]
        meter[f"{stage}_in"] += used.input_tokens
        meter[f"{stage}_out"] += used.output_tokens
        meter[f"{stage}_usd"] += (used.input_tokens * price_in
                                  + used.output_tokens * price_out) / 1_000_000
        return reply

    client.messages.create = timed


def watch_step(module, name, key):
    real = getattr(module, name)

    def timed(*args, **kwargs):
        start = time.perf_counter()
        try:
            return real(*args, **kwargs)
        finally:
            meter[key] += (time.perf_counter() - start) * 1000

    setattr(module, name, timed)


def percentile(values, p):
    ordered = sorted(values)
    return ordered[math.ceil(p * len(ordered) / 100) - 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--tag", default="smoke")
    args = ap.parse_args()

    # scorer.client and answer.client are separate objects, so the two are metered apart
    watch_model(answer.client, "answer")
    watch_model(scorer.client, "judge")
    watch_step(answer, "price_lookup", "price_ms")
    watch_step(answer, "vector_search", "search_ms")
    watch_step(answer, "expand_references", "xref_ms")

    prefix_to_doc, known_docs = scorer.load_doc_map()
    with open(GOLDEN, newline="", encoding="utf-8-sig") as f:
        questions = [q for q in csv.DictReader(f) if q["id"] not in scorer.NOT_SCOREABLE]
    if args.limit:
        questions = questions[: args.limit]

    answer.reference()                      # load once so it is not timed
    answer.vector_search("warm up", 1)      # load the embedding model

    rows = []
    for q in questions:
        forbidden = {prefix_to_doc[p.strip()] for p in q["must_not_cite_files"].split(",")
                     if p.strip() in prefix_to_doc}
        for run in range(1, args.runs + 1):
            meter.clear()
            row = {"id": q["id"], "run": run}
            try:
                start = time.perf_counter()
                res = answer.answer_question(q["question"], "rag_on")
                total_ms = (time.perf_counter() - start) * 1000
                text = res["answer"] or ""
                verdict = scorer.judge(q["question"], q["correct_answer"], text)
                cited = {m.group(1) for m in scorer.CITE_RE.finditer(text)} & known_docs
                hit = sorted(cited & forbidden)
                ok = verdict == "correct" or (
                    q["expected_behavior"] == "refuse" and verdict == "abstained")
                row.update(error="", verdict=verdict, passed=int(ok and not hit),
                           forbidden_cited=";".join(hit), attempts=res["attempts"],
                           total_ms=round(total_ms), answer=text.replace("\n", " ")[:600])
            except Exception as exc:  # record and carry on
                row.update(error=type(exc).__name__, verdict="error", passed=0,
                           forbidden_cited="", attempts=0, total_ms=0, answer="")
            for key in ("search_ms", "xref_ms", "price_ms", "answer_ms", "judge_ms"):
                row[key] = round(meter[key])
            for key in ("answer_in", "answer_out", "judge_in", "judge_out"):
                row[key] = int(meter[key])
            for key in ("answer_usd", "judge_usd"):
                row[key] = round(meter[key], 6)
            rows.append(row)
            print(f"{q['id']} run{run} {row['verdict']:9} pass={row['passed']} "
                  f"time={row['total_ms']}ms answer=${row['answer_usd']:.6f} "
                  f"judge=${row['judge_usd']:.6f} {row['error']}")

    good = [r for r in rows if not r["error"]]
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    summary = {"run_at": datetime.now().isoformat(timespec="seconds"), "commit": commit,
               "golden_set": GOLDEN.name, "answer_model": answer.MODEL,
               "judge_model": scorer.JUDGE_MODEL, "questions": len(questions),
               "runs": args.runs, "errors": len(rows) - len(good),
               "passed": f"{sum(r['passed'] for r in good)}/{len(good)}"}
    if good:
        n = len(good)
        for key in ("answer_in", "answer_out", "judge_in", "judge_out"):
            summary[f"avg_{key}_tokens"] = round(sum(r[key] for r in good) / n)
        summary["answer_usd_per_question"] = round(sum(r["answer_usd"] for r in good) / n, 6)
        summary["answer_usd_per_1000"] = round(summary["answer_usd_per_question"] * 1000, 3)
        summary["retried_answers"] = sum(r["attempts"] > 1 for r in good)
        for key in ("total_ms", "search_ms", "answer_ms"):
            for p in (50, 95):
                summary[f"{key}_p{p}"] = percentile([r[key] for r in good], p)
    summary["run_cost_usd"] = round(sum(r["answer_usd"] + r["judge_usd"] for r in rows), 4)
    verdicts = defaultdict(set)
    for r in good:
        verdicts[r["id"]].add(r["passed"])
    summary["changed_between_runs"] = sorted(k for k, v in verdicts.items() if len(v) > 1)
    summary["failed_ids"] = sorted({r["id"] for r in rows if not r["passed"]})

    OUT.mkdir(parents=True, exist_ok=True)
    stem = OUT / f"rag_v2_baseline_answers_{args.tag}"
    with open(f"{stem}.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    Path(f"{stem}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print()
    for key, value in summary.items():
        print(f"{key:26} {value}")


if __name__ == "__main__":
    main()

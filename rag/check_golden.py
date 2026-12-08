"""Check a v2 question file against the real chunks. No database, no model calls.

Run `python -m ingest.ids` first, so that chunks.jsonl is current.
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHUNKS = ROOT / "corpus_v2" / "parsed" / "chunks.jsonl"


def main(name: str) -> None:
    chunks = {}
    for line in CHUNKS.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        chunks[record["stable_id"]] = record
    with open(ROOT / "eval" / "golden_v2" / name, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    problems = []
    for row in rows:
        sources = [s for s in row["source_ids"].split(";") if s]
        if row["expected_behavior"] == "answer" and not sources:
            problems.append(f"{row['id']}: no source chunk")
        if row["type"] == "multi" and len(sources) < 2:
            problems.append(f"{row['id']}: multi-hop needs at least 2 chunks")
        for source in sources:
            chunk = chunks.get(source)
            if chunk is None:
                problems.append(f"{row['id']}: unknown chunk {source}")
            elif chunk["status"] != "approved":
                problems.append(f"{row['id']}: {source} is {chunk['status']}")
            elif chunk["tenant_id"] != row["asker_tenant"]:
                problems.append(f"{row['id']}: {source} belongs to another tenant")
        for trap in [t for t in (row.get("trap_ids") or "").split(";") if t]:
            if trap not in chunks:
                problems.append(f"{row['id']}: unknown trap chunk {trap}")
            elif trap in sources:
                problems.append(f"{row['id']}: {trap} is listed as both source and trap")
    ids = Counter(row["id"] for row in rows)
    problems += [f"{i}: ID used twice" for i, n in ids.items() if n > 1]

    print(f"questions  {len(rows)}")
    for kind, n in Counter(row["type"] for row in rows).items():
        print(f"  {kind:10} {n}")
    print(f"problems   {len(problems)}")
    for problem in problems:
        print("  " + problem)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tune.csv")

"""Give every chunk a stable ID and its metadata. No database, no model calls."""
import contextlib
import csv
import hashlib
import io
import json
import re
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from ingest.chunk import chunk_record
from ingest.loaders import LOADERS

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "corpus_v2" / "parsed" / "chunks.jsonl"

def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "text"


def local_id(chunk, row: dict, seen: Counter) -> str:
    """The part of the ID inside one document. Based on what the text is, not on its position."""
    if chunk.clause_id:
        base = chunk.clause_id
    elif row["file_format"] == "xlsx":
        base = slug(chunk.content.split(":")[0])  # the row's own label, e.g. inr
    elif chunk.is_ocr:
        base = f"page{chunk.page or 1}-ocr"  # numbers read by OCR are not trusted
    else:
        base = slug(chunk.section_ref or f"page{chunk.page or 1}")
    seen[base] += 1
    numbered_by_order = chunk.is_ocr and not chunk.clause_id
    if numbered_by_order or seen[base] > 1:
        return f"{base}-{seen[base]}"
    return base


def load_entities() -> tuple[dict, dict]:
    """entities.csv lists every named thing once. doc_entities.csv says what a document is about."""
    patterns = {r["entity_id"]: re.compile(r["pattern"])
                for r in read_csv(ROOT / "corpus_v2" / "entities.csv")}
    declared: dict = {}
    for row in read_csv(ROOT / "corpus_v2" / "doc_entities.csv"):
        if row["entity_id"] not in patterns:
            raise SystemExit(f"doc_entities.csv uses an unknown entity: {row['entity_id']}")
        declared.setdefault(row["doc_id"], []).append(row["entity_id"])
    return patterns, declared


def load_titles() -> dict:
    """doc_titles.csv names every document, with the company in the name."""
    return {r["doc_id"]: r["title"] for r in read_csv(ROOT / "corpus_v2" / "doc_titles.csv")}


def context_line(title: str, section_ref: str | None) -> str:
    """Where a chunk comes from. Skips the section when it only repeats the title."""
    if section_ref and section_ref.lower() not in title.lower():
        return f"{title} > {section_ref}"
    return title


def build() -> list[dict]:
    patterns, declared = load_entities()
    titles = load_titles()

    sources = [(ROOT / "corpus", r) for r in read_csv(ROOT / "corpus" / "manifest.csv")]
    sources += [(ROOT / "corpus_v2", r) for r in read_csv(ROOT / "corpus_v2" / "manifest.csv")]

    records = []
    for folder, row in sources:
        options = {}
        if row.get("header_rows"):
            options["header_rows"] = tuple(int(n) for n in row["header_rows"].split(";"))
        with contextlib.redirect_stdout(io.StringIO()):  # parser messages are shown by parse_check
            units = LOADERS[row["file_format"]](folder / row["path"], **options)
        chunks = chunk_record(SimpleNamespace(doc_id=row["doc_id"], units=units))
        tenant = row.get("tenant_id") or "arcaence"  # version 1 files all belong to Arcaence
        seen: Counter = Counter()
        title = titles.get(row["doc_id"])
        if not title:
            raise SystemExit(f"doc_titles.csv has no title for: {row['doc_id']}")
        for c in chunks:
            context = context_line(title, c.section_ref)
            found = [i for i, pattern in patterns.items() if pattern.search(c.content)]
            records.append({
                "stable_id": f"{tenant}:{c.doc_id}:{local_id(c, row, seen)}",
                "tenant_id": tenant,
                "doc_id": c.doc_id,
                "clause_id": c.clause_id,
                "status": row["status"],
                "source_type": row["source_type"],
                "version": row["version"] or None,
                "effective_date": row["effective_date"] or None,
                "authority_rank": int(row["authority_rank"]),
                "section_ref": c.section_ref,
                "page": c.page,
                "is_ocr": c.is_ocr,
                "entity_ids": sorted(set(found + declared.get(c.doc_id, []))),
                "content_hash": hashlib.sha256(c.content.encode("utf-8")).hexdigest()[:12],
                "content": c.content,  # what we show and cite
                "context": context,
                "search_text": f"{context}\n{c.content}",  # what we embed and search
            })
    return records


def main() -> None:
    records = build()
    repeats = [i for i, n in Counter(r["stable_id"] for r in records).items() if n > 1]
    if repeats:
        raise SystemExit(f"IDs are not unique: {repeats[:10]}")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    print(f"chunks              {len(records)}")
    print(f"unique stable IDs   {len({r['stable_id'] for r in records})}")
    print(f"ID from clause no.  {sum(1 for r in records if r['clause_id'])}")
    print(f"ID from other rules {sum(1 for r in records if not r['clause_id'])}")
    print(f"with entities       {sum(1 for r in records if r['entity_ids'])}")
    print(f"entities in use     {len({e for r in records for e in r['entity_ids']})}")
    print(f"with context        {sum(1 for r in records if r['context'])}")
    for tenant, n in Counter(r["tenant_id"] for r in records).items():
        print(f"  tenant {tenant:13} {n}")
    for r in records:
        if r["stable_id"] == "arcaence:affiliate_terms:2.1":
            print(f"\nexample search_text:\n{r['search_text']}")


if __name__ == "__main__":
    main()

"""Parse and chunk the v2 corpus for hand-checking. No database, no model calls."""
import csv
from pathlib import Path
from types import SimpleNamespace

from ingest.chunk import chunk_record
from ingest.loaders import LOADERS

CORPUS = Path(__file__).resolve().parents[2] / "corpus_v2"
OUT = CORPUS / "parsed"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    with open(CORPUS / "manifest.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    total = 0
    by_status = {}
    by_tenant = {}
    for row in rows:
        options = {}
        if row.get("header_rows"):  # spreadsheets: which rows hold the column names
            options["header_rows"] = tuple(int(n) for n in row["header_rows"].split(";"))
        units = LOADERS[row["file_format"]](CORPUS / row["path"], **options)
        chunks = chunk_record(SimpleNamespace(doc_id=row["doc_id"], units=units))
        blocks = [
            f"--- chunk {c.chunk_index} | clause={c.clause_id} | page={c.page} | ocr={c.is_ocr}\n{c.content}"
            for c in chunks
        ]
        (OUT / f"{row['doc_id']}.txt").write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
        numbered = sum(1 for c in chunks if c.clause_id)
        total += len(chunks)
        by_tenant[row["tenant_id"]] = by_tenant.get(row["tenant_id"], 0) + len(chunks)
        by_status[row["status"]] = by_status.get(row["status"], 0) + len(chunks)
        print(f"{row['doc_id']:22} chunks={len(chunks):3} with_clause_id={numbered:3}")
    print(f"{'TOTAL':22} chunks={total:3}")
    for status, count in by_status.items():
        print(f"  {status:20} chunks={count:3}")
    for tenant, count in by_tenant.items():
        print(f"  tenant {tenant:13} chunks={count:3}")


if __name__ == "__main__":
    main()

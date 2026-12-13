"""Load the v2 corpus into documents_v2 and chunks_v2. Version 1 tables are not touched.

Run from the rag folder:  uv run python -m ingest.load_v2
Safe to run again: it replaces the v2 rows in one transaction.
"""
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

from ingest.embed import get_model
from ingest.ids import ROOT, build, load_titles, read_csv


def documents() -> list[tuple]:
    titles = load_titles()
    rows = []
    for folder in ("corpus", "corpus_v2"):
        for r in read_csv(ROOT / folder / "manifest.csv"):
            rows.append((
                r.get("tenant_id") or "arcaence", r["doc_id"], titles[r["doc_id"]],
                Path(r["path"]).name, r["source_type"], r["file_format"],
                r["version"] or None, r["status"], int(r["authority_rank"]),
                r["effective_date"] or None,
            ))
    return rows


def main() -> None:
    load_dotenv()
    records = build()
    docs = documents()
    print(f"embedding {len(records)} chunks...")
    vectors = list(get_model().embed([r["search_text"] for r in records]))

    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        with conn.cursor() as cur:
            cur.execute("delete from documents_v2")  # chunks_v2 rows go with them
            cur.executemany(
                "insert into documents_v2 (tenant_id, doc_id, title, filename, source_type, "
                "file_format, version, status, authority_rank, effective_date) "
                "values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                docs,
            )
            cur.executemany(
                "insert into chunks_v2 (stable_id, tenant_id, doc_id, clause_id, section_ref, "
                "page, is_ocr, entity_ids, content, context, search_text, content_hash, embedding) "
                "values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector)",
                [
                    (r["stable_id"], r["tenant_id"], r["doc_id"], r["clause_id"],
                     r["section_ref"], r["page"], r["is_ocr"], r["entity_ids"], r["content"],
                     r["context"], r["search_text"], r["content_hash"],
                     "[" + ",".join(f"{x:.6f}" for x in v) + "]")
                    for r, v in zip(records, vectors)
                ],
            )
            cur.execute("select count(*) from documents_v2")
            print(f"documents in database  {cur.fetchone()[0]}")
            cur.execute(
                "select c.tenant_id, d.status, count(*) from chunks_v2 c "
                "join documents_v2 d using (tenant_id, doc_id) group by 1, 2 order by 1, 2"
            )
            total = 0
            for tenant, status, n in cur.fetchall():
                total += n
                print(f"  {tenant:13} {status:11} {n}")
            print(f"chunks in database     {total}")


if __name__ == "__main__":
    main()

"""Copy the project data into one SQLite file for ad-hoc SQL queries.

The csv and jsonl files stay the source of truth; this file is rebuilt from
scratch on every run and the app does not read it. Tables: documents,
sources_info, links, audit_log, references and passages (all chunking methods,
with a "strategy" column). Join passages to the other tables on doc_id + version.
"""
import sqlite3
from pathlib import Path

import pandas as pd

from embed import CHUNKS_DIR, load_chunks

DATABASE = Path("data/corpus.db")
# every csv we keep becomes a table with the same name
TABLES = {
    "documents": Path("data/documents.csv"),
    "sources_info": Path("data/sources_info.csv"),
    "links": Path("data/links.csv"),
    "audit_log": Path("data/audit_log.csv"),
    "references": Path("data/references.csv"),
}


def flat(chunk):
    # sqlite has no lists, so ["Metformin", "Insulin"] -> "Metformin; Insulin" (same as labelled_chunks.csv)
    return {k: "; ".join(v) if isinstance(v, list) else v for k, v in chunk.items()}


if __name__ == "__main__":
    passages = []
    for path in sorted(CHUNKS_DIR.glob("*.jsonl")):
        for c in load_chunks(path):
            passages.append({"strategy": path.stem, **flat(c)})
    passages = pd.DataFrame(passages)

    # rebuilt from scratch every time, the csv/jsonl files stay the source
    with sqlite3.connect(DATABASE) as db:
        for name, path in TABLES.items():
            if path.exists():
                table = pd.read_csv(path)
                table.to_sql(name, db, if_exists="replace", index=False)
                print(f"{name}: {len(table)} rows")
        passages.to_sql("passages", db, if_exists="replace", index=False)
        print(f"passages: {len(passages)} rows")
        print(f"saved {DATABASE}")

        # example question: where are the contraindications in the current documents?
        print(pd.read_sql("""
            SELECT p.title, s.evidence_type, s.region, COUNT(*) AS contraindication_passages
            FROM passages p
            JOIN sources_info s ON s.doc_id = p.doc_id AND s.version = p.version
            WHERE p.strategy = 'section' AND p.status = 'current'
              AND p.clinical_tags LIKE '%contraindication%'
            GROUP BY p.doc_id
            ORDER BY contraindication_passages DESC
        """, db).to_string(index=False))
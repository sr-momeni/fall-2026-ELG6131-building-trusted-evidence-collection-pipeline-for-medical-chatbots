import csv
import json
from pathlib import Path

from parsers import read_csv, read_html, read_json, read_pdf, read_txt, read_xml

CATALOG = Path("data/documents.csv")
INTERIM_DIR = Path("data/interim")

# file ending -> the reader that opens it
READERS = {
    ".pdf": read_pdf,
    ".html": read_html,
    ".json": read_json,
    ".xml": read_xml,
    ".csv": read_csv,
    ".txt": read_txt,
}


if __name__ == "__main__":
    with open(CATALOG, encoding="utf-8", newline="") as f:
        catalog = list(csv.DictReader(f))

    for row in catalog:
        out_file = INTERIM_DIR / row["doc_id"] / f"v{row['version']}.json"
        if out_file.exists():
            print(f"{row['doc_id']} v{row['version']}: already extracted")
            continue

        file = Path(row["file"])
        reader = READERS.get(file.suffix.lower())
        if reader is None:
            print(f"{row['doc_id']} v{row['version']}: no reader for {file.suffix} files, skipped")
            continue

        result = reader(file)
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")

        empty = sum(1 for p in result["pages"] if not p["text"].strip())
        print(f"{row['doc_id']} v{row['version']}: {len(result['pages'])} pages, "
              f"{len(result['toc'])} headings, {empty} empty pages")
import csv
import json
import re
from pathlib import Path

import pytest

DICTIONARY = Path("docs/metadata_dictionary.md")
CSV_FILES = {"Documents": "data/documents.csv", "Source info": "data/sources_info.csv", "Links": "data/links.csv",
             "References": "data/references.csv"}


def section_text(section):
    # the table under "## <section>"
    return DICTIONARY.read_text(encoding="utf-8").split(f"## {section}")[1].split("\n## ")[0]


def fields_in(section):
    # field names = first column of the table
    return re.findall(r"^\| `(\w+)` \|", section_text(section), flags=re.M)


def required_in(section):
    # fields with "yes" in the last column
    return re.findall(r"^\| `(\w+)` \|.*\| yes \|$", section_text(section), flags=re.M)


def is_empty(value):
    return value is None or value == "" or value == []


def csv_columns(path):
    with open(path, encoding="utf-8") as f:
        return next(csv.reader(f))


def test_documents_fields():
    assert fields_in("Documents") == csv_columns("data/documents.csv")


def test_source_info_fields():
    assert fields_in("Source info") == csv_columns("data/sources_info.csv")


def test_link_fields():
    if not Path("data/links.csv").exists():
        pytest.skip("no link-only sources yet")
    assert fields_in("Links") == csv_columns("data/links.csv")


def test_reference_fields():
    if not Path("data/references.csv").exists():
        pytest.skip("no references yet, run clean.py first")
    assert fields_in("References") == csv_columns("data/references.csv")


def test_chunk_fields():
    files = sorted(Path("data/chunks").glob("*.jsonl"))
    if not files:
        pytest.skip("no chunks yet, run chunk.py and label.py first")
    for path in files:
        with open(path, encoding="utf-8") as f:
            chunk = json.loads(f.readline())
        assert fields_in("Chunks") == list(chunk), path.name


def test_every_table_has_required_fields():
    for section in ["Chunks", *CSV_FILES]:
        assert required_in(section), f"no required fields marked in {section}"


def test_required_fields_are_filled():
    problems = []
    for section, path in CSV_FILES.items():
        if not Path(path).exists():
            continue
        required = required_in(section)
        with open(path, encoding="utf-8", newline="") as f:
            # line 1 is the header
            for line, row in enumerate(csv.DictReader(f), start=2):
                problems += [f"{path} line {line}: {field} is empty" for field in required if is_empty(row[field])]
    required = required_in("Chunks")
    for path in sorted(Path("data/chunks").glob("*.jsonl")):
        with open(path, encoding="utf-8") as f:
            for line, text in enumerate(f, start=1):
                chunk = json.loads(text)
                problems += [f"{path.name} line {line}: {field} is empty" for field in required if is_empty(chunk[field])]
    # show the first 10, not thousands
    assert not problems, "\n".join(problems[:10])
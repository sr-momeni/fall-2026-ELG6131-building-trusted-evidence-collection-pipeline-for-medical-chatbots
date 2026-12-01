import csv
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

import yaml
from langdetect import DetectorFactory, detect

# same text -> same language answer every run
DetectorFactory.seed = 0

CATALOG = Path("data/documents.csv")
INTERIM_DIR = Path("data/interim")
PROCESSED_DIR = Path("data/processed")
REPORT = Path("reports/quality_report.csv")
RULES = Path("configs/normalize.yaml")
ABBREVIATIONS = Path("data/abbreviations.csv")
REFERENCES = Path("data/references.csv")

# a line on this share of pages is a header/footer, not content
REPEAT_SHARE = 0.4
MIN_PAGES = 3

# "References", "7 References", "Bibliography", "Reference list"
REFERENCE_HEADING = re.compile(r"(\d+(\.\d+)*\.?\s*)?(references|bibliography|reference list)", re.I)
# "1. Smith J ...", "[12] WHO ...", "3) Lee K ..." start a new reference
NUMBERED = re.compile(r"^\[?\d{1,3}[.\])]\s", re.M)


def shape(line):
    # "Page 5 of 52" and "Page 6 of 52" should count as the same line
    return re.sub(r"\d+", "#", line)


def find_repeated_lines(pages):
    # web pages and api answers are one page, nothing can repeat
    if len(pages) < MIN_PAGES:
        return set()
    counts = Counter()
    for p in pages:
        counts.update({shape(line) for line in p["lines"]})
    limit = REPEAT_SHARE * len(pages)
    return {s for s, n in counts.items() if n >= limit and re.search(r"[A-Za-z]", s)}


def is_junk(line, repeated):
    if shape(line) in repeated:
        return True
    if re.fullmatch(r"\d+", line):       # page numbers
        return True
    if re.search(r"\.{5,}", line):       # contents page "Overview ........ 4"
        return True
    return False


def standardize(text, rules):
    # "ﬁrst" -> "first", "kg/m²" -> "kg/m2"
    text = unicodedata.normalize("NFKC", text)
    for old, new in rules["characters"].items():
        text = text.replace(old, new)
    # "• Offer" or a bullet alone on its line -> "- Offer"
    signs = "".join(re.escape(b) for b in rules.get("bullets", []))
    if signs:
        text = re.sub(rf"^[ \t]*[{signs}][ \t]*\n?(?=\S)", "- ", text, flags=re.M)
    for old, new in rules["units"].items():
        text = re.sub(re.escape(old) + r"(?![A-Za-z])", new, text, flags=re.IGNORECASE)
    return text


def long_form(short, before):
    # walk back through the words before "(BP)", matching P then B;
    # the first letter must start a word (Schwartz & Hearst 2003)
    s, l = len(short) - 1, len(before) - 1
    while s >= 0:
        c = short[s].lower()
        if not c.isalnum():
            s -= 1
            continue
        while l >= 0 and (before[l].lower() != c or (s == 0 and l > 0 and before[l - 1].isalnum())):
            l -= 1
        if l < 0:
            return None
        l -= 1
        s -= 1
    return before[l + 1:].strip()


def find_abbreviations(text, found):
    # "blood pressure (BP)" -> found["BP"] = "blood pressure"
    for m in re.finditer(r"\(([A-Za-z][A-Za-z0-9-]{1,9})\)", text):
        short = m.group(1)
        if not any(c.isupper() for c in short):
            continue
        words = text[:m.start()].split()[-min(len(short) + 5, len(short) * 2):]
        full = long_form(short, " ".join(words))
        if full and len(full) > len(short):
            found.setdefault(short, full)


def expand_abbreviations(text, abbreviations, headings):
    lines = text.split("\n")
    for short, full in abbreviations.items():
        # page already writes the full words, nothing to add
        if full.lower() in text.lower():
            continue
        pattern = rf"(?<![\w-]){re.escape(short)}(?![\w-])"
        for i, line in enumerate(lines):
            # headings stay as they are, chunk.py finds them by their exact text
            if line not in headings and re.search(pattern, line):
                lines[i] = re.sub(pattern, f"{short} ({full})", line, count=1)
                break
    return "\n".join(lines)


def find_references(pages, headings):
    # everything after a "References" heading, until the next heading, is the reference list
    references, inside = [], False
    for p in pages:
        for block in p["text"].split("\n\n"):
            lines = block.split("\n")
            if REFERENCE_HEADING.fullmatch(lines[0].strip()):
                inside = True
                lines = lines[1:]
            elif inside and lines[0].strip() in headings:
                inside = False
            if not inside:
                continue
            text = "\n".join(lines)
            # one paragraph can hold several numbered references
            parts = NUMBERED.split(text) if NUMBERED.search(text) else [text]
            for ref in parts:
                ref = " ".join(ref.split())
                if len(ref.split()) >= 5:
                    references.append(ref)
    return references


def count_list_items(pages):
    return sum(line.startswith("- ") for p in pages for line in p["text"].split("\n"))


def find_language(pages):
    text = " ".join(p["text"] for p in pages)[:5000]
    return detect(text) if text.strip() else "unknown"


def clean_document(raw, rules):
    pages = []
    for p in raw["pages"]:
        lines = [" ".join(line.split()) for line in p["text"].split("\n")]
        # empty lines stay, they mark where a paragraph ends
        pages.append({"page": p["page"], "lines": lines})

    repeated = find_repeated_lines(pages)

    cleaned = []
    removed_lines = 0
    for p in pages:
        keep = [l for l in p["lines"] if not is_junk(l, repeated)]
        removed_lines += len(p["lines"]) - len(keep)
        text = "\n".join(keep)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()   # one blank line between paragraphs is enough
        text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)   # join words split by a hyphen at line end
        text = standardize(text, rules)
        if text:
            cleaned.append({"page": p["page"], "text": text})

    return cleaned, removed_lines


def load_catalog():
    with open(CATALOG, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


if __name__ == "__main__":
    catalog = load_catalog()
    rules = yaml.safe_load(RULES.read_text(encoding="utf-8"))

    # 1) clean every document
    results = []
    for row in catalog:
        name = f"{row['doc_id']}/v{row['version']}.json"
        raw = json.loads((INTERIM_DIR / name).read_text(encoding="utf-8"))
        cleaned, removed_lines = clean_document(raw, rules)
        results.append((row, name, raw, cleaned, removed_lines))

    # 2) a page that is word for word the same in different documents
    #    is publisher boilerplate (legal notes etc.), not medical content.
    #    compare by title: an old and new version of one guideline share pages on purpose
    owners = {}
    for row, name, raw, cleaned, removed_lines in results:
        for p in cleaned:
            owners.setdefault(p["text"], set()).add(row["title"].strip().lower())
    boilerplate = {text for text, docs in owners.items() if len(docs) > 1}

    # 3) learn the abbreviations the documents define themselves
    abbreviations = {}
    for row, name, raw, cleaned, removed_lines in results:
        for p in cleaned:
            if p["text"] not in boilerplate:
                find_abbreviations(p["text"], abbreviations)
    with open(ABBREVIATIONS, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["short", "full"])
        writer.writerows(sorted(abbreviations.items(), key=lambda a: a[0].lower()))
    print(f"{len(abbreviations)} abbreviations found, saved to {ABBREVIATIONS}")

    # 4) save cleaned text and collect numbers for the report
    report = []
    all_references = []
    for row, name, raw, cleaned, removed_lines in results:
        toc = [[level, standardize(title, rules), page] for level, title, page in raw["toc"]]
        # only pdfs have headings found by font size
        found = [[level, standardize(title, rules), page] for level, title, page in raw.get("headings", [])]
        headings = {" ".join(title.split()) for level, title, page in toc + found}
        pages = [{"page": p["page"], "text": expand_abbreviations(p["text"], abbreviations, headings)}
                 for p in cleaned if p["text"] not in boilerplate]
        language = find_language(pages)
        # tables keep their rows, only characters and units are standardized
        tables = [{"page": t["page"], "text": standardize(t["text"], rules)} for t in raw.get("tables", [])]
        references = find_references(pages, headings)
        all_references += [{"doc_id": row["doc_id"], "version": row["version"], "number": n, "reference": ref}
                           for n, ref in enumerate(references, start=1)]

        out_file = PROCESSED_DIR / name
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(json.dumps({"pages": pages, "toc": toc, "headings": found, "tables": tables,
                                        "references": references, "language": language},
                                       ensure_ascii=False, indent=1), encoding="utf-8")

        chars_before = sum(len(p["text"]) for p in raw["pages"])
        chars_after = sum(len(p["text"]) for p in pages)
        # pdf_url only matters for files that came through a pdf button
        needed = ["title", "published", "sha256"] + (["pdf_url"] if row["file"].endswith(".pdf") else [])
        missing = [k for k in needed if not row[k]]

        report.append({
            "doc_id": row["doc_id"],
            "version": row["version"],
            "status": row["status"],
            "language": language,
            "pages": len(raw["pages"]),
            "empty_pages": len(raw["pages"]) - len(cleaned),
            "boilerplate_pages": len(cleaned) - len(pages),
            "lines_removed": removed_lines,
            "chars_before": chars_before,
            "chars_after": chars_after,
            "removed_pct": round(100 * (1 - chars_after / chars_before), 1) if chars_before else 0,
            "missing_metadata": ";".join(missing) or "none",
            "has_toc": bool(raw["toc"]),
            "tables": len(tables),
            "references": len(references),
            "list_items": count_list_items(pages),
        })

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    with open(REPORT, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=report[0].keys())
        writer.writeheader()
        writer.writerows(report)

    with open(REFERENCES, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["doc_id", "version", "number", "reference"])
        writer.writeheader()
        writer.writerows(all_references)

    for r in report:
        print(f"{r['doc_id']} v{r['version']}: {r['pages']} pages, {r['language']}, {r['empty_pages']} empty, "
              f"{r['boilerplate_pages']} boilerplate, {r['tables']} tables, {r['references']} references, "
              f"{r['list_items']} list items, {r['removed_pct']}% text removed, missing: {r['missing_metadata']}")
    print(f"report saved to {REPORT}, references saved to {REFERENCES}")
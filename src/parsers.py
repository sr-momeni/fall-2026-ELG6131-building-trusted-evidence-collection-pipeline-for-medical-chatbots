import csv
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter

import pymupdf
from bs4 import BeautifulSoup

# every reader returns the same shape:
# {"pages": [{"page": 1, "text": "..."}], "toc": [[level, heading, page]]}
# read_pdf also adds "headings" in the same shape as toc, and "tables": [{"page": 3, "text": "| Drug | Dose |..."}]

# parts of a web page that are not content
NOT_CONTENT = ["script", "style", "nav", "header", "footer", "aside", "form", "button"]

# shorter values are ids, codes or dates, not medical text
MIN_WORDS = 5


def one_page(text, toc=None):
    lines = [" ".join(line.split()) for line in text.split("\n")]
    text = "\n".join(line for line in lines if line)
    return {"pages": [{"page": 1, "text": text}], "toc": toc or []}


def from_parts(parts):
    # parts = [(name, text)] -> name becomes a heading, text goes under it
    lines, toc = [], []
    for name, text in parts:
        # "dosage_and_administration" or "AbstractText" -> "Dosage and administration", "Abstract text"
        heading = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).replace("_", " ").capitalize()
        lines += [heading, text]
        toc.append([1, heading, 1])
    return one_page("\n".join(lines), toc)


def pdf_headings(doc):
    # same idea as pymupdf4llm: the font size used for most letters is normal text,
    # lines printed bigger are headings, the biggest size is level 1
    sizes = Counter()
    lines = []
    for n, page in enumerate(doc, start=1):
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                text = " ".join("".join(span["text"] for span in line["spans"]).split())
                if not text:
                    continue
                size = round(max(span["size"] for span in line["spans"]))
                sizes[size] += len(text)
                lines.append((size, text, n))
    if not sizes:
        return []
    normal = sizes.most_common(1)[0][0]
    bigger = sorted({size for size in sizes if size > normal}, reverse=True)
    return [[bigger.index(size) + 1, text, n] for size, text, n in lines
            if size > normal and any(c.isalpha() for c in text)]


def table_text(rows):
    # [["Drug", "Dose"], ["Amlodipine", "5 mg"]] -> a markdown table, first row = header
    rows = [[" ".join((cell or "").split()) for cell in row] for row in rows]
    lines = ["| " + " | ".join(row) + " |" for row in rows]
    lines.insert(1, "|" + "---|" * len(rows[0]))
    return "\n".join(lines)


def is_contents(rows):
    # a contents page drawn as a grid: every row ends in a page number ("Introduction | 1", "Foreword | vii")
    # a long title wraps onto the next row, that row's last cell is empty, so skip empty ones
    last = [row[-1].strip().lower() for row in rows if row[-1].strip()]
    return bool(last) and all(re.fullmatch(r"\d+|[ivxlc]+", cell) for cell in last)


def read_pdf(path):
    doc = pymupdf.open(path)
    pages = []
    tables = []
    for n, page in enumerate(doc, start=1):
        # tables drawn with lines, read as rows and columns (same finder pymupdf4llm uses)
        for t in page.find_tables().tables:
            if t.row_count < 2 or t.col_count < 2:
                continue
            # text of each cell read from its box, keeps the spaces ("Starting dose", "2.5 mg")
            rows = [[page.get_textbox(cell) if cell else "" for cell in row.cells] for row in t.rows]
            if not is_contents(rows):
                tables.append({"page": n, "text": table_text(rows)})
        # one text block = one paragraph on the page (b[6] == 0 means text, 1 is an image)
        # table text stays here too, so nothing is lost if a box was taken for a table by mistake
        blocks = [b[4].strip() for b in page.get_text("blocks") if b[6] == 0]
        # blank line between paragraphs so chunk.py can see where they end
        pages.append({"page": n, "text": "\n\n".join(blocks)})
    # toc = the pdf's own bookmarks, headings = found by font size (bookmarks can be messy)
    return {"pages": pages, "toc": doc.get_toc(), "headings": pdf_headings(doc), "tables": tables}


def read_html(path):
    soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
    for tag in soup(NOT_CONTENT):
        tag.decompose()
    body = soup.find("main") or soup.body or soup

    # a web page has no pages, so it is all page 1
    toc = []
    for h in body.find_all(["h1", "h2", "h3"]):
        title = " ".join(h.get_text().split())
        if title:
            toc.append([int(h.name[1]), title, 1])

    return one_page(body.get_text("\n"), toc)


def json_parts(data, name=""):
    if isinstance(data, dict):
        for key, value in data.items():
            yield from json_parts(value, key)
    elif isinstance(data, list):
        for value in data:
            yield from json_parts(value, name)
    elif isinstance(data, str) and len(data.split()) >= MIN_WORDS:
        yield name, data


def read_json(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    return from_parts(json_parts(data))


def read_xml(path):
    parts = []
    for el in ET.parse(path).getroot().iter():
        text = "".join(el.itertext())
        # keep the smallest element that still holds a sentence
        bigger_child = any(len("".join(c.itertext()).split()) >= MIN_WORDS for c in el)
        if len(text.split()) >= MIN_WORDS and not bigger_child:
            # some xml carries html inside, e.g. "<p>Blood pressure is ...</p>"
            text = BeautifulSoup(text, "html.parser").get_text(" ")
            # "{http://www.w3.org/2005/Atom}summary" -> "summary"
            name = el.tag.split("}")[-1]
            parts.append((name, " ".join(text.split())))
    return from_parts(parts)


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    # one row = one line, e.g. "drug: metformin; dose: 500 mg"
    lines = ["; ".join(f"{k}: {v}" for k, v in row.items() if v) for row in rows]
    return one_page("\n".join(lines))


def read_txt(path):
    return one_page(path.read_text(encoding="utf-8"))
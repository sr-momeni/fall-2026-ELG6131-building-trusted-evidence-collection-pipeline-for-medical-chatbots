import csv
import re
import sys
from pathlib import Path

import pymupdf
import yaml
from bs4 import BeautifulSoup
from langdetect import DetectorFactory, detect

from read_pages import find_authority

CATALOG = Path("data/documents.csv")
PUBLISHERS = Path("configs/publishers.yaml")
RAW_DIR = Path("data/raw")
OUT = Path("data/sources_info.csv")
LINKS = Path("data/links.csv")
TAXONOMY = Path("configs/taxonomy.yaml")
# same answer every run
DetectorFactory.seed = 0
UNKNOWN_PUBLISHER = {"update_frequency": "unknown", "allowed": "link_only", "sensitivity": "restricted",
                     "region": "unknown"}


def pdf_text(pdf_file, first=5, last=3):
    # licence and ISBN are printed on the first or last pages
    with pymupdf.open(pdf_file) as pdf:
        pages = set(range(min(first, len(pdf)))) | set(range(max(0, len(pdf) - last), len(pdf)))
        return " ".join(pdf[i].get_text() for i in sorted(pages))


def find_authors(file, soup):
    # the author the file itself stores: pdf properties, else the web page's author tags
    author = ""
    if file.suffix == ".pdf":
        with pymupdf.open(file) as pdf:
            author = (pdf.metadata or {}).get("author") or ""
    if not author.strip():
        tags = soup.find_all("meta", attrs={"name": re.compile(r"^(author|citation_author|dc\.creator)$", re.I)})
        author = "; ".join(t.get("content", "") for t in tags)
    return " ".join(author.split())


def find_identifiers(text, front, soup):
    # standard ids: ISBN anywhere on the first/last pages, DOI only near the start
    # (the end can be a reference list full of other papers' DOIs)
    text, front = " ".join(text.split()), " ".join(front.split())
    found = []
    for isbn in re.findall(r"ISBN[\s:]*((?:97[89][\s-]?)?(?:\d[\s-]?){9}[\dX])", text):
        found.append("ISBN " + re.sub(r"\s", "", isbn))
    tag = soup.find("meta", attrs={"name": re.compile(r"^(citation_doi|dc\.identifier)$", re.I)})
    if tag and tag.get("content", "").startswith("10."):
        found.append("DOI " + tag["content"])
    for doi in re.findall(r"(?:doi:\s*|doi\.org/)(10\.\d{4,9}/[^\s,;]+)", front, re.I):
        found.append("DOI " + doi.rstrip("."))
    # same id printed twice -> keep it once, in order
    return "; ".join(dict.fromkeys(found)) or "none found"


def find_licence(text):
    text = " ".join(text.split())
    cc = re.search(r"CC BY[-A-Z]*\s*\d\.\d(\s*IGO)?", text)
    if cc:
        return cc.group(0)
    # "© NICE 2019" or "© 2026 WHO"
    copyright = re.search(r"©\s*[^.;]{2,40}?\d{4}", text) or re.search(r"©\s*\d{4}[^.;]{0,30}", text)
    if copyright:
        return copyright.group(0).strip()
    return "not found"


def find_language(text):
    text = " ".join(text.split())[:5000]
    return detect(text) if text else "unknown"


def evidence_type(title, url, types):
    # first kind whose keyword is in the title or link
    words = f"{title} {url}".lower()
    for name, kind in types.items():
        if any(k in words for k in kind["keywords"]):
            return name, kind
    print(f"{title}: no evidence type matched, add a keyword in {TAXONOMY}", file=sys.stderr)
    return "unknown", {"audience": "unknown", "use": "unknown"}


def describe(title, url, kind_types):
    name, kind = evidence_type(title, url, kind_types)
    return {"evidence_type": name, "intended_audience": kind["audience"], "intended_use": kind["use"]}


def access_level(rules):
    # the licence comes first: no permission -> nobody reads it, whatever the sensitivity
    if rules["allowed"] in ("link_only", "ask_first"):
        return rules["allowed"]
    return rules["sensitivity"]


if __name__ == "__main__":
    with open(CATALOG, encoding="utf-8", newline="") as f:
        catalog = list(csv.DictReader(f))
    with open(PUBLISHERS, encoding="utf-8") as f:
        publishers = yaml.safe_load(f)["publishers"]
    with open(TAXONOMY, encoding="utf-8") as f:
        types = yaml.safe_load(f)["evidence_types"]

    rows = []
    for doc in catalog:
        file = Path(doc["file"])

        if file.suffix == ".pdf":
            # found through a web page with a download button
            html = (RAW_DIR / doc["doc_id"] / "page.html").read_text(encoding="utf-8")
            text = pdf_text(file)
            front = pdf_text(file, last=0)
            access = "web page + PDF"
        else:
            # the file itself came straight from the url
            text = file.read_text(encoding="utf-8")
            if file.suffix == ".html":
                html = text
                # search the words people see, not the page code
                text = BeautifulSoup(html, "html.parser").get_text(" ")
                front = text[:5000]
                access = "web page"
            else:
                html = ""
                front = text[:5000]
                access = f"API ({file.suffix[1:]})"
        soup = BeautifulSoup(html, "html.parser")

        rules = publishers.get(doc["publisher"])
        if not rules:
            # nobody decided yet, so keep only the link
            print(f"{doc['doc_id']}: {doc['publisher']} not in {PUBLISHERS}, using link_only",
                  file=sys.stderr)
            rules = UNKNOWN_PUBLISHER

        rows.append({
            "doc_id": doc["doc_id"],
            "version": doc["version"],
            "authority": find_authority(soup, doc["publisher"]),
            "authors": find_authors(file, soup) or find_authority(soup, doc["publisher"]),
            "identifiers": find_identifiers(text, front, soup),
            "coverage": doc["title"],
            "language": find_language(text),
            **describe(doc["title"], doc["page_url"], types),
            "region": rules["region"],
            "access_method": access,
            "licence": find_licence(text),
            "update_frequency": rules["update_frequency"],
            "allowed": rules["allowed"],
            "sensitivity": rules["sensitivity"],
            "access_level": access_level(rules),
        })

    # link-only sources: we never stored their text, so there is no licence to read
    if LINKS.exists():
        with open(LINKS, encoding="utf-8", newline="") as f:
            for link in csv.DictReader(f):
                rules = publishers.get(link["publisher"]) or UNKNOWN_PUBLISHER
                rows.append({
                    "doc_id": link["doc_id"],
                    "version": "",
                    "authority": link["publisher"],
                    "authors": link["publisher"],
                    "identifiers": "not stored",
                    "coverage": link["title"],
                    # only the title is stored, so the language comes from it
                    "language": find_language(link["title"]),
                    **describe(link["title"], link["page_url"], types),
                    "region": rules["region"],
                    "access_method": "link only",
                    "licence": "not stored",
                    "update_frequency": rules["update_frequency"],
                    "allowed": rules["allowed"],
                    "sensitivity": rules["sensitivity"],
                    "access_level": access_level(rules),
                })

    with open(OUT, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    for r in rows:
        print(f"{r['doc_id']} v{r['version']}: {r['authors']} | {r['identifiers']} | {r['language']} | "
              f"{r['evidence_type']} | {r['region']} | {r['access_level']}")
    print(f"saved {OUT}")
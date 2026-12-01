import csv
import hashlib
import os
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

import pymupdf
import requests
import yaml

from extract import READERS
from read_pages import original_url, read_page

# what the server says the file is -> file ending we save it with
FILE_TYPES = {
    "application/pdf": ".pdf",
    "text/html": ".html",
    "application/json": ".json",
    "application/xml": ".xml",
    "text/xml": ".xml",
    "application/atom+xml": ".xml",
    "text/csv": ".csv",
    "text/plain": ".txt",
}

SOURCES = Path("configs/sources.yaml")
RAW_DIR = Path("data/raw")
CATALOG = Path("data/documents.csv")
PUBLISHERS = Path("configs/publishers.yaml")
# sources we may only point to: title, dates and link, never the text
LINKS = Path("data/links.csv")
# every change to the corpus, lines are only added, never changed
AUDIT_LOG = Path("data/audit_log.csv")

# some sites block the default python user agent
HEADERS = {"User-Agent": "Mozilla/5.0 (ehealth course project)"}

COLUMNS = ["doc_id", "version", "title", "publisher", "topic", "published",
           "last_updated", "page_url", "pdf_url", "file", "sha256",
           "downloaded", "status"]
AUDIT_COLUMNS = ["time", "doc_id", "version", "event", "details"]
LINK_COLUMNS = ["doc_id", "title", "publisher", "topic", "published", "last_updated", "page_url", "checked"]


def load_sources():
    with open(SOURCES, encoding="utf-8") as f:
        return yaml.safe_load(f)["documents"]


def load_catalog():
    if not CATALOG.exists():
        return []
    with open(CATALOG, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def save_catalog(rows):
    with open(CATALOG, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def load_rules():
    # what each publisher allows (store_text, ask_first, link_only)
    if not PUBLISHERS.exists():
        return {}
    with open(PUBLISHERS, encoding="utf-8") as f:
        return {name: rules["allowed"] for name, rules in yaml.safe_load(f)["publishers"].items()}


def load_links():
    if not LINKS.exists():
        return {}
    with open(LINKS, encoding="utf-8", newline="") as f:
        return {row["doc_id"]: row for row in csv.DictReader(f)}


def save_links(links):
    with open(LINKS, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=LINK_COLUMNS)
        writer.writeheader()
        writer.writerows(links.values())


def publisher_of(doc):
    # same rule as read_page: website address without "www."
    return urlparse(original_url(doc.get("page_url") or doc["url"])).netloc.replace("www.", "")


def ingest_link(doc, links):
    # only read the web page for its title and dates, the pdf is never downloaded
    url = doc.get("page_url") or doc["url"]
    info = read_page(download(url).text, url)
    old = links.get(doc["id"])
    if old and (old["title"], old["last_updated"]) == (info["title"], info["last_updated"] or ""):
        print(f"{doc['id']}: link only, unchanged")
        return None
    links[doc["id"]] = {"doc_id": doc["id"], "title": info["title"], "publisher": info["publisher"],
                        "topic": doc["topic"], "published": info["published"],
                        "last_updated": info["last_updated"], "page_url": url,
                        "checked": date.today().isoformat()}
    print(f"{doc['id']}: link only, saved title and link")
    return "link updated" if old else "link added"


def download(url):
    resp = requests.get(url, headers=HEADERS, timeout=60)
    resp.raise_for_status()
    return resp


def validate_pdf(content):
    """Reject non-PDF, unreadable, repaired/truncated, or encrypted downloads."""
    if b"%PDF-" not in content[:1024]:
        raise ValueError("download is not a PDF (missing PDF header)")
    try:
        with pymupdf.open(stream=content, filetype="pdf") as pdf:
            if not pdf.is_pdf or pdf.needs_pass or pdf.is_repaired or len(pdf) == 0:
                raise ValueError("PDF is empty, encrypted, or requires repair")
            # Force page parsing before accepting the download into the catalog.
            for page in pdf:
                page.get_text()
    except Exception as exc:
        raise ValueError(f"invalid PDF download: {exc}") from exc


def write_pdf(path, content):
    """Replace a file only after all bytes have been written successfully."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as f:
            temporary = Path(f.name)
            f.write(content)
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def local_file_matches(row):
    path = Path(row["file"])
    return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"]


def readable_text(path):
    return [page["text"] for page in READERS[path.suffix](path)["pages"]]


def same_text(content, ending, old_file):
    # open the new download with the same reader extract.py uses, then compare the text
    if not old_file.is_file() or ending not in READERS:
        return False
    with tempfile.TemporaryDirectory() as folder:
        new_file = Path(folder) / f"new{ending}"
        new_file.write_bytes(content)
        return readable_text(new_file) == readable_text(old_file)


def ingest_one(doc, catalog):
    page = download(doc["page_url"])
    info = read_page(page.text, doc["page_url"])
    if not info["pdf_url"]:
        raise ValueError("no PDF link found on the source page")

    pdf = download(info["pdf_url"]).content
    validate_pdf(pdf)
    sha256 = hashlib.sha256(pdf).hexdigest()
    folder = RAW_DIR / doc["id"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "page.html").write_text(page.text, encoding="utf-8")

    old_versions = [row for row in catalog if row["doc_id"] == doc["id"]]
    matching = [row for row in old_versions if row["sha256"] == sha256]
    for row in matching:
        if local_file_matches(row):
            print(f"{doc['id']} v{row['version']}: unchanged; local PDF verified")
        else:
            write_pdf(Path(row["file"]), pdf)
            print(f"{doc['id']} v{row['version']}: restored missing or corrupted PDF")

    if not matching:
        version = max((int(row["version"]) for row in old_versions), default=0) + 1
        file = folder / f"v{version}.pdf"
        if file.exists():
            raise FileExistsError(f"refusing to overwrite uncatalogued PDF: {file}")
        write_pdf(file, pdf)
        catalog.append({
            "doc_id": doc["id"],
            "version": version,
            "topic": doc["topic"],
            "page_url": doc["page_url"],
            "file": file.as_posix(),
            "sha256": sha256,
            "downloaded": date.today().isoformat(),
            **info,
        })
        print(f"{doc['id']}: saved version {version}")

    complete = True
    for row in old_versions:
        if row["sha256"] != sha256 and not local_file_matches(row):
            complete = False
            print(
                f"{doc['id']} v{row['version']}: recovery incomplete: historical PDF "
                f"is missing or corrupted at {row['file']}; current download has a "
                f"different hash. Restore an archived copy matching {row['sha256']}. "
                "Historical file and catalog entry were preserved.",
                file=sys.stderr,
            )
    return complete


def ingest_direct(doc, catalog):
    # the url is the file itself (api answer or web page), no pdf to look for
    resp = download(doc["url"])
    kind = resp.headers.get("Content-Type", "").split(";")[0].strip().lower()
    ending = FILE_TYPES.get(kind)
    if not ending:
        raise ValueError(f"unknown file type from server: {kind}")
    if ending == ".pdf":
        validate_pdf(resp.content)

    sha256 = hashlib.sha256(resp.content).hexdigest()
    old_versions = [row for row in catalog if row["doc_id"] == doc["id"]]
    for row in old_versions:
        if row["sha256"] == sha256:
            if not local_file_matches(row):
                write_pdf(Path(row["file"]), resp.content)
                print(f"{doc['id']} v{row['version']}: restored missing or corrupted file")
            else:
                print(f"{doc['id']} v{row['version']}: unchanged")
            return True

    # some feeds stamp the time they answered, e.g. <updated>2026-11-17T21:29:59Z</updated>,
    # so the file is different on every download. Only new text counts as a new version
    if old_versions:
        latest = max(old_versions, key=lambda row: int(row["version"]))
        if same_text(resp.content, ending, Path(latest["file"])):
            print(f"{doc['id']} v{latest['version']}: unchanged text (only a timestamp or layout changed)")
            return True

    # a web page has its own title and dates, an api answer does not
    if ending == ".html":
        info = read_page(resp.text, doc["url"])
    else:
        info = {"title": doc["id"].replace("_", " ").capitalize(),
                "publisher": urlparse(doc["url"]).netloc.replace("www.", ""),
                "published": "", "last_updated": ""}

    version = max((int(row["version"]) for row in old_versions), default=0) + 1
    file = RAW_DIR / doc["id"] / f"v{version}{ending}"
    write_pdf(file, resp.content)
    catalog.append({
        "doc_id": doc["id"],
        "version": version,
        "title": info["title"],
        "publisher": info["publisher"],
        "topic": doc["topic"],
        "published": info["published"],
        "last_updated": info["last_updated"],
        "page_url": doc["url"],
        "pdf_url": "",
        "file": file.as_posix(),
        "sha256": sha256,
        "downloaded": date.today().isoformat(),
    })
    print(f"{doc['id']}: saved version {version} ({ending})")
    return True


def update_status(catalog):
    # same title = same guideline, the newest one is current
    newest = {}
    for row in sorted(catalog, key=lambda r: (r["last_updated"] or r["published"] or "", int(r["version"]))):
        newest[row["title"].strip().lower()] = row

    for row in catalog:
        if newest[row["title"].strip().lower()] is row:
            row["status"] = "current"
        else:
            row["status"] = "superseded"


def find_changes(before, catalog, now):
    # before = {(doc_id, version): status} from the start of the run
    events = []
    for row in catalog:
        key = (row["doc_id"], str(row["version"]))
        if key not in before:
            events.append({"time": now, "doc_id": key[0], "version": key[1], "event": "added",
                           "details": f"{row['status']}, sha256 {row['sha256'][:12]}"})
        elif before[key] != row["status"]:
            events.append({"time": now, "doc_id": key[0], "version": key[1], "event": row["status"],
                           "details": f"was {before[key]}"})
    return events


def write_audit(events):
    if not events:
        return
    new_file = not AUDIT_LOG.exists()
    AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
    # "a" = add to the end of the file
    with open(AUDIT_LOG, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=AUDIT_COLUMNS)
        if new_file:
            writer.writeheader()
        writer.writerows(events)


def main():
    catalog = load_catalog()
    failed = False
    now = datetime.now().isoformat(sep=" ", timespec="minutes")
    before = {(row["doc_id"], str(row["version"])): row["status"] for row in catalog}
    events = []
    rules = load_rules()
    links = load_links()

    for doc in load_sources():
        try:
            if rules.get(publisher_of(doc)) == "link_only":
                event = ingest_link(doc, links)
                if event:
                    events.append({"time": now, "doc_id": doc["id"], "version": "", "event": event,
                                   "details": "title and link only, text not stored"})
                continue
            fetch = ingest_direct if "url" in doc else ingest_one
            if not fetch(doc, catalog):
                failed = True
        except (requests.RequestException, OSError, ValueError) as e:
            failed = True
            print(f"{doc['id']}: ingestion failed - {e}", file=sys.stderr)
            events.append({"time": now, "doc_id": doc["id"], "version": "", "event": "failed",
                           "details": str(e)})

    update_status(catalog)
    save_catalog(catalog)
    if links:
        save_links(links)
    write_audit(find_changes(before, catalog, now) + events)
    print(f"catalog: {len(catalog)} versions in {CATALOG}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
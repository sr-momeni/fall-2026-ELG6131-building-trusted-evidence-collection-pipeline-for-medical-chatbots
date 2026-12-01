import csv
from pathlib import Path
from types import SimpleNamespace

import ingest

ESC = {"id": "esc_htn_2024", "topic": "hypertension",
       "page_url": "https://www.escardio.org/guidelines/elevated-blood-pressure-and-hypertension/"}
INFO = {"title": "2024 ESC Guidelines for the Management of Elevated Blood Pressure and Hypertension",
        "publisher": "escardio.org", "published": "2024-12-11", "last_updated": "2024-12-11",
        "pdf_url": "https://example.invalid/esc.pdf"}


def test_link_only_source_keeps_title_and_link_but_no_text(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    Path("data").mkdir()
    monkeypatch.setattr(ingest, "load_sources", lambda: [ESC])
    monkeypatch.setattr(ingest, "load_rules", lambda: {"escardio.org": "link_only"})
    monkeypatch.setattr(ingest, "read_page", lambda *_: INFO.copy())
    downloaded = []
    monkeypatch.setattr(ingest, "download", lambda url: downloaded.append(url) or SimpleNamespace(text="<html></html>"))

    assert ingest.main() == 0
    assert ingest.main() == 0

    # only the web page was opened, never the pdf
    assert downloaded == [ESC["page_url"]] * 2
    assert not Path("data/raw").exists()
    with open("data/documents.csv", encoding="utf-8") as f:
        assert list(csv.DictReader(f)) == []
    with open("data/links.csv", encoding="utf-8") as f:
        links = list(csv.DictReader(f))
    assert [(l["doc_id"], l["title"], l["page_url"]) for l in links] == [(ESC["id"], INFO["title"], ESC["page_url"])]
    # second run found nothing new, so only one line in the diary
    with open("data/audit_log.csv", encoding="utf-8") as f:
        assert [l["event"] for l in csv.DictReader(f)] == ["link added"]
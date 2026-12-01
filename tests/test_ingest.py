import copy
import hashlib
from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest
import requests

import ingest


def pdf_bytes(text):
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), text)
        return pdf.tobytes()


@pytest.fixture
def setup(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ingest, "RAW_DIR", Path("data/raw"))
    monkeypatch.setattr(ingest, "CATALOG", Path("data/documents.csv"))
    doc = {"id": "fixture", "page_url": "https://fixture.invalid", "topic": "test"}
    info = {"title": "Synthetic guideline", "publisher": "fixture", "published": "2020-01-01",
            "last_updated": "2020-01-01", "pdf_url": "https://fixture.invalid/test.pdf"}
    monkeypatch.setattr(ingest, "read_page", lambda *_: info.copy())
    monkeypatch.setattr(ingest.requests, "get", lambda *a, **k: pytest.fail("Unexpected network access"))
    old, new = pdf_bytes("Version one"), pdf_bytes("Version two")
    def serve(content):
        def download(url):
            return SimpleNamespace(text="<html>fixture</html>", content=content)
        monkeypatch.setattr(ingest, "download", download)
    serve(old)
    row = {"doc_id": "fixture", "version": "1", "topic": "test", "page_url": doc["page_url"],
           "file": "data/raw/fixture/v1.pdf", "sha256": hashlib.sha256(old).hexdigest(),
           "downloaded": "2020-01-02", "status": "current", **info}
    return SimpleNamespace(doc=doc, row=row, old=old, new=new, serve=serve)


@pytest.mark.parametrize("state", ["missing", "corrupted", "valid"])
def test_matching_hash_recovers_without_catalog_changes(setup, state, monkeypatch):
    s = setup
    path = Path(s.row["file"])
    if state != "missing":
        path.parent.mkdir(parents=True)
        path.write_bytes(s.old if state == "valid" else b"broken")
    before = copy.deepcopy(s.row)
    catalog = [s.row]
    if state == "valid":
        monkeypatch.setattr(ingest, "write_pdf", lambda *_: pytest.fail("Valid file rewritten"))
    assert ingest.ingest_one(s.doc, catalog) is True
    assert path.read_bytes() == s.old
    assert catalog == [before]
    assert ingest.ingest_one(s.doc, catalog) is True
    assert catalog == [before]


def test_recovery_uses_catalog_path(setup):
    s = setup
    s.row["file"] = "data/archive/custom-v1.pdf"
    assert ingest.ingest_one(s.doc, [s.row]) is True
    assert Path(s.row["file"]).read_bytes() == s.old


def test_new_version_preserves_history(setup):
    s = setup
    path = Path(s.row["file"])
    path.parent.mkdir(parents=True)
    path.write_bytes(s.old)
    before = copy.deepcopy(s.row)
    catalog = [s.row]
    s.serve(s.new)
    assert ingest.ingest_one(s.doc, catalog) is True
    assert len(catalog) == 2
    assert catalog[0] == before
    assert path.read_bytes() == s.old
    assert Path(catalog[1]["file"]).read_bytes() == s.new
    assert catalog[1]["version"] == 2
    assert ingest.ingest_one(s.doc, catalog) is True
    assert len(catalog) == 2


@pytest.mark.parametrize("state", ["missing", "corrupted"])
def test_new_download_cannot_restore_other_historical_hash(setup, state, capsys):
    s = setup
    path = Path(s.row["file"])
    if state == "corrupted":
        path.parent.mkdir(parents=True)
        path.write_bytes(b"old damaged bytes")
    before = copy.deepcopy(s.row)
    catalog = [s.row]
    s.serve(s.new)
    assert ingest.ingest_one(s.doc, catalog) is False
    assert catalog[0] == before
    assert len(catalog) == 2
    assert Path(catalog[1]["file"]).read_bytes() == s.new
    if state == "missing":
        assert not path.exists()
    else:
        assert path.read_bytes() == b"old damaged bytes"
    assert "recovery incomplete" in capsys.readouterr().err


@pytest.mark.parametrize("content", [b"", b"<html>Error</html>", b"%PDF-1.7\nnot a PDF"])
def test_invalid_pdf_does_not_mutate_catalog_or_history(setup, content):
    s = setup
    catalog = [copy.deepcopy(s.row)]
    before = copy.deepcopy(catalog)
    s.serve(content)
    with pytest.raises(ValueError, match="PDF"):
        ingest.ingest_one(s.doc, catalog)
    assert catalog == before
    assert not list(Path(".").rglob("*.pdf"))


def test_truncated_pdf_is_rejected(setup):
    s = setup
    truncated = s.old[:s.old.rfind(b"startxref")]
    s.serve(truncated)
    catalog = []
    with pytest.raises(ValueError, match="PDF"):
        ingest.ingest_one(s.doc, catalog)
    assert catalog == []


@pytest.mark.parametrize("failed_url", ["https://fixture.invalid", "https://fixture.invalid/test.pdf"])
def test_download_failure_is_reported_and_main_returns_failure(setup, monkeypatch, capsys, failed_url):
    s = setup
    Path("data").mkdir()
    ingest.save_catalog([s.row])
    original = ingest.download
    def fail(url):
        if url == failed_url:
            raise requests.HTTPError("synthetic HTTP failure")
        return original(url)
    monkeypatch.setattr(ingest, "download", fail)
    monkeypatch.setattr(ingest, "load_sources", lambda: [s.doc])
    assert ingest.main() == 1
    assert "ingestion failed" in capsys.readouterr().err
    assert ingest.load_catalog() == [s.row]


def test_main_reports_incomplete_recovery_but_saves_new_version(setup, monkeypatch, capsys):
    s = setup
    Path("data").mkdir()
    ingest.save_catalog([s.row])
    s.serve(s.new)
    monkeypatch.setattr(ingest, "load_sources", lambda: [s.doc])
    assert ingest.main() == 1
    assert len(ingest.load_catalog()) == 2
    assert not Path(s.row["file"]).exists()
    assert "recovery incomplete" in capsys.readouterr().err


def test_write_failure_leaves_existing_corrupted_file_intact(setup, monkeypatch):
    s = setup
    path = Path(s.row["file"])
    path.parent.mkdir(parents=True)
    path.write_bytes(b"original damaged bytes")
    def fail(*_):
        raise OSError("synthetic replacement failure")
    monkeypatch.setattr(ingest.os, "replace", fail)
    before = copy.deepcopy(s.row)
    with pytest.raises(OSError):
        ingest.ingest_one(s.doc, [s.row])
    assert path.read_bytes() == b"original damaged bytes"
    assert s.row == before
    assert not list(path.parent.glob("*.tmp"))


def test_missing_pdf_link_is_an_error(setup, monkeypatch):
    monkeypatch.setattr(ingest, "read_page", lambda *_: {"pdf_url": None})
    with pytest.raises(ValueError, match="no PDF link"):
        ingest.ingest_one(setup.doc, [])


def test_version_number_uses_max_and_preserves_uncatalogued_files(setup):
    s = setup
    s.row["version"] = "3"
    s.row["file"] = "data/raw/fixture/v3.pdf"
    path = Path(s.row["file"])
    path.parent.mkdir(parents=True)
    path.write_bytes(s.old)
    s.serve(s.new)
    orphan = path.parent / "v4.pdf"
    orphan.write_bytes(b"untracked historical file")
    with pytest.raises(FileExistsError):
        ingest.ingest_one(s.doc, [s.row])
    assert orphan.read_bytes() == b"untracked historical file"


def test_main_successful_recovery_returns_zero(setup, monkeypatch):
    s = setup
    Path("data").mkdir()
    ingest.save_catalog([s.row])
    monkeypatch.setattr(ingest, "load_sources", lambda: [s.doc])
    assert ingest.main() == 0
    assert ingest.load_catalog() == [s.row]
    assert Path(s.row["file"]).read_bytes() == s.old


def test_main_invalid_pdf_reports_failure(setup, monkeypatch, capsys):
    s = setup
    Path("data").mkdir()
    ingest.save_catalog([s.row])
    s.serve(b"<html>Not a PDF</html>")
    monkeypatch.setattr(ingest, "load_sources", lambda: [s.doc])
    assert ingest.main() == 1
    assert "ingestion failed" in capsys.readouterr().err
    assert ingest.load_catalog() == [s.row]

import csv
from pathlib import Path

import ingest


def row(version, status):
    return {"doc_id": "nice_ng136", "version": version, "status": status, "sha256": "9a1c" * 16}


def test_new_version_and_status_change_are_logged(monkeypatch, tmp_path):
    monkeypatch.setattr(ingest, "AUDIT_LOG", tmp_path / "audit_log.csv")
    before = {("nice_ng136", "1"): "current"}
    catalog = [row("1", "superseded"), row(2, "current")]

    ingest.write_audit(ingest.find_changes(before, catalog, "2026-11-17 16:40"))
    ingest.write_audit(ingest.find_changes(before, catalog, "2026-11-18 09:00"))

    with open(tmp_path / "audit_log.csv", encoding="utf-8") as f:
        lines = list(csv.DictReader(f))
    # second run adds to the end, first run's lines stay
    assert [(l["version"], l["event"]) for l in lines] == [("1", "superseded"), ("2", "added")] * 2
    assert lines[0]["time"] == "2026-11-17 16:40"


def test_nothing_changed_writes_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(ingest, "AUDIT_LOG", tmp_path / "audit_log.csv")
    catalog = [row("1", "current")]
    ingest.write_audit(ingest.find_changes({("nice_ng136", "1"): "current"}, catalog, "now"))
    assert not Path(tmp_path / "audit_log.csv").exists()


FEED = ('<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Hypertension</title>'
        '<summary>High blood pressure is a common condition that raises heart risk.</summary>'
        '<updated>{}</updated></entry></feed>')


def test_new_timestamp_only_is_not_a_new_version(tmp_path):
    old_file = tmp_path / "v1.xml"
    old_file.write_text(FEED.format("2026-11-17T15:35:06Z"), encoding="utf-8")
    new_time = FEED.format("2026-11-17T21:29:59Z").encode()
    new_text = new_time.replace(b"common", b"very common")
    assert ingest.same_text(new_time, ".xml", old_file)
    assert not ingest.same_text(new_text, ".xml", old_file)
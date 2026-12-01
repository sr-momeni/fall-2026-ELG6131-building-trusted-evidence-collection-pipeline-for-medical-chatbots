import faiss
import numpy as np

from ingest import update_status
from search import search


def row(version, last_updated, title="Hypertension in adults"):
    return {"doc_id": "nice_ng136", "version": str(version), "title": title,
            "published": "2019-08-28", "last_updated": last_updated}


def test_newest_version_is_current():
    catalog = [row(1, "2023-11-21"), row(2, "2026-02-26")]
    update_status(catalog)
    assert catalog[0]["status"] == "superseded"
    assert catalog[1]["status"] == "current"


def test_title_case_and_spaces_dont_matter():
    catalog = [row(1, "2023-11-21"), row(2, "2026-02-26", title=" hypertension IN adults ")]
    update_status(catalog)
    assert [r["status"] for r in catalog] == ["superseded", "current"]


def test_different_guidelines_are_both_current():
    catalog = [row(1, "2023-11-21"), row(1, "2021-08-24", title="WHO hypertension guideline")]
    update_status(catalog)
    assert [r["status"] for r in catalog] == ["current", "current"]


class SameVector:
    # fake model: every text gets the same vector, so old and new chunks tie
    def encode(self, texts, normalize_embeddings=True):
        return np.ones((len(texts), 4), dtype="float32") / 2


def test_search_never_returns_superseded():
    chunks = [{"text": "offer ABPM", "status": "superseded"},
              {"text": "offer ABPM", "status": "current"}] * 5
    index = faiss.IndexFlatIP(4)
    index.add(SameVector().encode([c["text"] for c in chunks]))

    results = search("how to confirm hypertension?", SameVector(), chunks, index, k=5)

    assert len(results) == 5
    assert all(c["status"] == "current" for c in results)


def test_old_versions_can_still_be_searched_on_purpose():
    chunks = [{"text": "offer ABPM", "status": "superseded"}]
    index = faiss.IndexFlatIP(4)
    index.add(SameVector().encode(["offer ABPM"]))
    assert search("q", SameVector(), chunks, index, current_only=False) == chunks
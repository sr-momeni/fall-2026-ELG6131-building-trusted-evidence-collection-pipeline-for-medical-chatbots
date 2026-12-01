import faiss
import numpy as np

import search
from describe_sources import access_level

LEVELS = {("guideline", "1"): "public", ("protocol", "1"): "restricted", ("waiting", "1"): "ask_first"}
ROLES = {"public": ["public"], "clinician": ["public", "restricted"],
         "admin": ["public", "restricted", "ask_first"]}


def chunk(doc_id):
    return {"doc_id": doc_id, "version": "1", "status": "current", "text": "offer ABPM"}


def test_access_level_licence_comes_first():
    assert access_level({"allowed": "store_text", "sensitivity": "public"}) == "public"
    assert access_level({"allowed": "store_text", "sensitivity": "restricted"}) == "restricted"
    assert access_level({"allowed": "ask_first", "sensitivity": "public"}) == "ask_first"
    assert access_level({"allowed": "link_only", "sensitivity": "public"}) == "link_only"


def test_each_role_sees_only_its_levels():
    chunks = [chunk("guideline"), chunk("protocol"), chunk("waiting"), chunk("unknown")]
    seen = {role: [c["doc_id"] for c in search.visible(chunks, role, LEVELS, ROLES)]
            for role in ["public", "clinician", "admin", "stranger"]}
    assert seen == {"public": ["guideline"], "clinician": ["guideline", "protocol"],
                    "admin": ["guideline", "protocol", "waiting"], "stranger": []}


class SameVector:
    def encode(self, texts, normalize_embeddings=True):
        return np.ones((len(texts), 4), dtype="float32") / 2


def test_public_search_never_returns_restricted(monkeypatch):
    monkeypatch.setattr(search, "load_access", lambda: (LEVELS, ROLES))
    chunks = [chunk("protocol"), chunk("guideline")] * 5
    index = faiss.IndexFlatIP(4)
    index.add(SameVector().encode([c["text"] for c in chunks]))

    results = search.search("how to confirm hypertension?", SameVector(), chunks, index, k=3, role="public")

    assert len(results) == 3
    assert all(c["doc_id"] == "guideline" for c in results)
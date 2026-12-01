import faiss
import numpy as np

import search


class SameVector:
    def encode(self, texts, normalize_embeddings=True):
        return np.ones((len(texts), 4), dtype="float32") / 2


def test_language_filter_keeps_languages_apart():
    chunks = [{"doc_id": "who_ar", "status": "current", "language": "ar", "text": "ارتفاع ضغط الدم"},
              {"doc_id": "nice", "status": "current", "language": "en", "text": "high blood pressure"}] * 3
    index = faiss.IndexFlatIP(4)
    index.add(SameVector().encode([c["text"] for c in chunks]))

    arabic = search.search("ضغط الدم", SameVector(), chunks, index, k=3, language="ar")
    both = search.search("blood pressure", SameVector(), chunks, index, k=6)

    assert [c["doc_id"] for c in arabic] == ["who_ar"] * 3
    assert {c["language"] for c in both} == {"ar", "en"}
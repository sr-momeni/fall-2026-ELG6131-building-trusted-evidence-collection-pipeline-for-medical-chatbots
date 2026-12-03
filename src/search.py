"""Search the passages the app uses, with the safety filters applied.

Order of the filters matters: every passage is ranked first, then old versions,
documents the role may not see and other languages are removed, and only then
the top k are kept. This way a filter never leaves fewer than k results when
enough allowed passages exist.

Run alone: python src/search.py <question>
"""
import csv
import sys
from pathlib import Path

import faiss
import yaml
from sentence_transformers import SentenceTransformer

from embed import CHUNKS_DIR, INDEX_DIR, MODEL_NAME, load_chunks

# best method from evaluate.py (ranks the right answer first most often)
STRATEGY = "section"
SOURCES_INFO = Path("data/sources_info.csv")
ACCESS = Path("configs/access.yaml")


def load_search(strategy=STRATEGY):
    model = SentenceTransformer(MODEL_NAME)
    chunks = load_chunks(CHUNKS_DIR / f"{strategy}.jsonl")
    index = faiss.read_index(str(INDEX_DIR / f"{strategy}.faiss"))
    return model, chunks, index


def load_access():
    # access level of every document version (from describe_sources.py) and the role rules
    with open(SOURCES_INFO, encoding="utf-8", newline="") as f:
        levels = {(r["doc_id"], r["version"]): r["access_level"] for r in csv.DictReader(f)}
    with open(ACCESS, encoding="utf-8") as f:
        roles = yaml.safe_load(f)["roles"]
    return levels, roles


def visible(chunks, role, levels, roles):
    # levels: {(doc_id, "version"): access level}, versions are strings because they come from a csv
    # unknown role or unknown document -> not shown
    allowed = set(roles.get(role, []))
    return [c for c in chunks if levels.get((c["doc_id"], str(c["version"]))) in allowed]


def search(question, model, chunks, index, k=5, current_only=True, role=None, language=None):
    vector = model.encode([question], normalize_embeddings=True)
    # rank all chunks, then drop old versions, so we still get k results
    _, ids = index.search(vector, len(chunks))
    results = [chunks[i] for i in ids[0]]
    if current_only:
        results = [c for c in results if c["status"] == "current"]
    # filter before anyone (user or llm) sees the text
    if role:
        results = visible(results, role, *load_access())
    # english and arabic kept apart, e.g. language="ar"
    if language:
        results = [c for c in results if c["language"] == language]
    return results[:k]


if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "How should a diagnosis of hypertension be confirmed?"
    model, chunks, index = load_search()
    for n, c in enumerate(search(question, model, chunks, index, role="public"), start=1):
        print(f"{n}. {c['title']} (v{c['version']}, {c['status']}) pages {c['page_start']}-{c['page_end']}")
        print(f"   {c['text'][:200]}...")
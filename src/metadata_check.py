import csv
from pathlib import Path

import faiss
from sentence_transformers import SentenceTransformer

from embed import CHUNKS_DIR, INDEX_DIR, MODEL_NAME, load_chunks
from evaluate import K, load_questions, mark, score
from label import build_lookup, download_mesh, find_terms, read_mesh

RESULTS = Path("reports/metadata_results.csv")
# usual constant for reciprocal rank fusion
RRF_K = 60


def shared(chunk, terms):
    return len(terms & set(chunk["mesh_terms"]))


def vector_only(ids, chunks, terms):
    return ids


def mesh_filter(ids, chunks, terms):
    # no medical term in the question -> nothing to filter on
    if not terms:
        return ids
    return [i for i in ids if shared(chunks[i], terms)]


def mesh_boost(ids, chunks, terms):
    if not terms:
        return ids
    # second ranking: most shared terms first, ties keep the vector order
    by_terms = sorted(ids, key=lambda i: -shared(chunks[i], terms))
    fused = {}
    for ranking in (ids, by_terms):
        for rank, i in enumerate(ranking, start=1):
            fused[i] = fused.get(i, 0) + 1 / (RRF_K + rank)
    return sorted(ids, key=lambda i: -fused[i])


METHODS = {"vector only": vector_only, "MeSH filter": mesh_filter, "MeSH boost": mesh_boost}


if __name__ == "__main__":
    lookup, _ = build_lookup(read_mesh(download_mesh()))
    model = SentenceTransformer(MODEL_NAME)
    questions = load_questions()
    q_vectors = model.encode([q["question"] for q in questions], normalize_embeddings=True)
    # label the questions with the same code as the chunks
    q_terms = [{heading for heading, trees in find_terms(q["question"], lookup)} for q in questions]

    results = []
    for path in sorted(CHUNKS_DIR.glob("*.jsonl")):
        chunks = load_chunks(path)
        index = faiss.read_index(str(INDEX_DIR / f"{path.stem}.faiss"))
        _, found_ids = index.search(q_vectors, len(chunks))
        # terms dropped as too common in this file can't be used
        known = {t for c in chunks for t in c["mesh_terms"]}
        terms = [t & known for t in q_terms]

        for name, method in METHODS.items():
            hit = mrr = 0
            for q, t, ids in zip(questions, terms, found_ids):
                ids = [i for i in ids if chunks[i]["status"] == "current"]
                top = method(ids, chunks, t)[:K]
                h, _, _, m, _ = score(mark(chunks, top, q), len(q["answers"]))
                hit += h
                mrr += m

            row = {
                "strategy": path.stem,
                "method": name,
                "questions_with_terms": sum(1 for t in terms if t),
                "Hit@5": round(hit / len(questions), 3),
                "MRR": round(mrr / len(questions), 3),
            }
            results.append(row)
            print(row)

    RESULTS.parent.mkdir(exist_ok=True)
    with open(RESULTS, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)
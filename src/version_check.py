"""Measure how often outdated guideline text reaches the top results.

Each chunking method is searched twice with the same questions: once with every
saved version ranked (filter off) and once with only current versions (filter on,
the way search.py works). The older NG136 copy in configs/sources.yaml makes sure
there is outdated text to find. Results go to reports/version_results.csv.
"""
import csv
from pathlib import Path

import faiss
from sentence_transformers import SentenceTransformer

from embed import CHUNKS_DIR, INDEX_DIR, MODEL_NAME, load_chunks
from evaluate import K, load_questions, mark, score

RESULTS = Path("reports/version_results.csv")


if __name__ == "__main__":
    model = SentenceTransformer(MODEL_NAME)
    questions = load_questions()
    q_vectors = model.encode([q["question"] for q in questions], normalize_embeddings=True)

    results = []
    for path in sorted(CHUNKS_DIR.glob("*.jsonl")):
        chunks = load_chunks(path)
        index = faiss.read_index(str(INDEX_DIR / f"{path.stem}.faiss"))
        _, found_ids = index.search(q_vectors, len(chunks))

        for version_filter in ["off", "on"]:
            old_results = 0      # outdated chunks in the top 5
            old_questions = 0    # questions with at least one outdated chunk
            hit = mrr = 0
            for q, ids in zip(questions, found_ids):
                if version_filter == "on":
                    ids = [i for i in ids if chunks[i]["status"] == "current"]
                top = ids[:K]
                old = sum(chunks[i]["status"] != "current" for i in top)
                old_results += old
                old_questions += old > 0
                h, _, _, m, _ = score(mark(chunks, top, q), len(q["answers"]))
                hit += h
                mrr += m

            row = {
                "strategy": path.stem,
                "version_filter": version_filter,
                "outdated_results": round(old_results / (K * len(questions)), 3),
                "questions_with_outdated": round(old_questions / len(questions), 3),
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
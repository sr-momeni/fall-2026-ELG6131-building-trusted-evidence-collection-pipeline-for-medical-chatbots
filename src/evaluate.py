"""Score every chunking method on the test questions.

A passage counts as the answer when it comes from the expected document and
holds at least MIN_OVERLAP of the words of the evidence sentence in
data/eval/questions.csv. Scores are averaged over all questions and written
to reports/retrieval_results.csv, one row per chunking method.
"""
import csv
import math
from pathlib import Path

import faiss
from sentence_transformers import SentenceTransformer

from embed import CHUNKS_DIR, INDEX_DIR, MODEL_NAME, load_chunks
from find_evidence import words

QUESTIONS = Path("data/eval/questions.csv")
RESULTS = Path("reports/retrieval_results.csv")
K = 5
METRICS = ["Hit@5", "P@5", "R@5", "MRR", "nDCG@5"]
# share of the evidence sentence's words a chunk must contain to count as the answer
MIN_OVERLAP = 0.8


def load_questions():
    # one row per place the answer is, so a question can have several rows
    questions = {}
    with open(QUESTIONS, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            q = questions.setdefault(row["question_id"], {"question": row["question"], "answers": []})
            q["answers"].append((row["doc_id"], words(row["evidence"])))
    return list(questions.values())


def matching_answer(chunk, q):
    # which answer row this chunk covers (same document and holds the evidence sentence), or None
    chunk_words = words(chunk["text"])
    for n, (doc_id, evidence) in enumerate(q["answers"]):
        if chunk["doc_id"] == doc_id and len(evidence & chunk_words) >= MIN_OVERLAP * len(evidence):
            return n
    return None


def mark(chunks, ids, q):
    # True only the first time an answer is found, repeats of the same answer don't count
    found = set()
    hits = []
    for i in ids:
        n = matching_answer(chunks[i], q)
        hits.append(n is not None and n not in found)
        if n is not None:
            found.add(n)
    return hits


def score(hits, total_answers):
    # hits: one True/False per result in rank order, True = a new answer found there
    # Hit@5: any answer in the top 5, P@5: share of the 5 results that are answers,
    # R@5: share of the question's answers found, MRR: 1 / rank of the first answer,
    # nDCG@5: answers ranked higher count more, divided by the best possible order
    found = sum(hits)
    hit = 1 if found else 0
    precision = found / K
    recall = found / total_answers
    mrr = 0
    for rank, h in enumerate(hits, start=1):
        if h:
            mrr = 1 / rank
            break
    dcg = sum(1 / math.log2(rank + 1) for rank, h in enumerate(hits, start=1) if h)
    ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(total_answers, K) + 1))
    return hit, precision, recall, mrr, dcg / ideal


if __name__ == "__main__":
    model = SentenceTransformer(MODEL_NAME)
    questions = load_questions()
    q_vectors = model.encode([q["question"] for q in questions], normalize_embeddings=True)

    results = []
    for path in sorted(CHUNKS_DIR.glob("*.jsonl")):
        chunks = load_chunks(path)
        index = faiss.read_index(str(INDEX_DIR / f"{path.stem}.faiss"))
        # rank all chunks, then keep current versions only (same as search.py)
        _, found_ids = index.search(q_vectors, len(chunks))

        totals = [0] * len(METRICS)
        for q, ids in zip(questions, found_ids):
            ids = [i for i in ids if chunks[i]["status"] == "current"][:K]
            hits = mark(chunks, ids, q)
            for n, value in enumerate(score(hits, len(q["answers"]))):
                totals[n] += value

        row = {"strategy": path.stem, "chunks": len(chunks), "questions": len(questions)}
        for name, total in zip(METRICS, totals):
            row[name] = round(total / len(questions), 3)
        results.append(row)
        print(row)

    RESULTS.parent.mkdir(exist_ok=True)
    with open(RESULTS, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)
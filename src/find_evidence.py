import csv
import json
import re
from pathlib import Path

from sentence_transformers import SentenceTransformer

from embed import MODEL_NAME

QUESTIONS = Path("data/eval/questions.csv")
PROCESSED_DIR = Path("data/processed")

# small words that say nothing about the answer
COMMON = {"the", "a", "an", "and", "or", "of", "to", "in", "for", "with", "is", "are", "be",
          "if", "on", "at", "by", "it", "as", "that", "this", "who", "should", "than"}


def words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower())) - COMMON


def sentences(text):
    # pdf lines break mid-sentence, so join them first
    text = " ".join(text.split())
    # cut after . ! ? and before a numbered recommendation "1.4.10"
    parts = re.split(r"(?<=[.!?])\s+|\s+(?=\d+\.\d+\.\d+\s)", text)
    return [p for p in parts if p]


def best_sentence(question, answer, text, model):
    # 1) keep the sentences with the most answer words in them
    target = words(answer)
    candidates = sentences(text)
    shares = [len(target & words(s)) / len(target) for s in candidates]
    top = max(shares)
    candidates = [s for s, share in zip(candidates, shares) if share == top]

    # 2) of those, the one closest in meaning to the question + answer
    vectors = model.encode([f"{question} {answer}"] + candidates, normalize_embeddings=True)
    similarity = vectors[1:] @ vectors[0]
    return candidates[similarity.argmax()], top


if __name__ == "__main__":
    model = SentenceTransformer(MODEL_NAME)
    with open(QUESTIONS, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    for row in rows:
        # already found on an earlier run, no need to redo it
        if row.get("evidence"):
            continue
        # page numbers were written for version 1 of each document
        doc = json.loads((PROCESSED_DIR / row["doc_id"] / "v1.json").read_text(encoding="utf-8"))
        pages = {int(p) for p in row["pages"].split(";")}
        # pages joined, a sentence can start on one page and end on the next
        text = " ".join(p["text"] for p in doc["pages"] if p["page"] in pages)
        row["evidence"], score = best_sentence(row["question"], row["answer"], text, model)
        print(f"{row['question_id']} ({score:.0%}, {len(row['evidence'].split())} words): {row['evidence'][:90]}")

    with open(QUESTIONS, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
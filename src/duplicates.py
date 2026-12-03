"""Find near-duplicate passages among the current section passages.

Each passage is turned into its set of 5-word phrases; two passages are near
duplicates when they share at least LIMIT of their phrases (Jaccard similarity).
Every pair is compared, which is fine for about a thousand passages.
Results go to reports/duplicates.csv.
"""
import csv
import re
from pathlib import Path

from embed import CHUNKS_DIR, load_chunks

STRATEGY = "section"
REPORT = Path("reports/duplicates.csv")

# share of 5-word phrases two passages have in common to count as near-duplicates
LIMIT = 0.5


def phrases(text, n=5):
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)}


def similarity(a, b):
    # jaccard: shared phrases / all phrases
    return len(a & b) / len(a | b) if a and b else 0


if __name__ == "__main__":
    chunks = [c for c in load_chunks(CHUNKS_DIR / f"{STRATEGY}.jsonl") if c["status"] == "current"]
    sets = [phrases(c["text"]) for c in chunks]

    pairs = []
    for i in range(len(chunks)):
        for j in range(i + 1, len(chunks)):
            score = similarity(sets[i], sets[j])
            if score >= LIMIT:
                a, b = chunks[i], chunks[j]
                pairs.append({
                    "chunk_a": a["chunk_id"], "pages_a": f"{a['page_start']}-{a['page_end']}",
                    "chunk_b": b["chunk_id"], "pages_b": f"{b['page_start']}-{b['page_end']}",
                    "same_document": a["doc_id"] == b["doc_id"],
                    "similarity": round(score, 2),
                    "text_a": a["text"][:150],
                })

    REPORT.parent.mkdir(exist_ok=True)
    with open(REPORT, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["chunk_a", "pages_a", "chunk_b", "pages_b",
                                               "same_document", "similarity", "text_a"])
        writer.writeheader()
        writer.writerows(pairs)

    across = sum(not p["same_document"] for p in pairs)
    print(f"{len(chunks)} current passages, {len(pairs)} near-duplicate pairs "
          f"({across} between different documents)")
    print(f"report saved to {REPORT}")
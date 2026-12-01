import json
from pathlib import Path

import faiss
from sentence_transformers import SentenceTransformer

CHUNKS_DIR = Path("data/chunks")
INDEX_DIR = Path("data/index")
MODEL_NAME = "BAAI/bge-small-en-v1.5"


def load_chunks(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


if __name__ == "__main__":
    model = SentenceTransformer(MODEL_NAME)
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    for path in sorted(CHUNKS_DIR.glob("*.jsonl")):
        chunks = load_chunks(path)
        texts = [c["text"] for c in chunks]
        vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=True)
        index = faiss.IndexFlatIP(vectors.shape[1])
        index.add(vectors)
        faiss.write_index(index, str(INDEX_DIR / f"{path.stem}.faiss"))
        print(f"{path.stem}: {index.ntotal} chunks")
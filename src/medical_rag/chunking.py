"""Deterministic fixed-word baseline for controlled experiments."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Chunk:
    document_id: str
    chunk_index: int
    start_word: int
    end_word: int
    text: str

def chunk_text(text: str, document_id: str, size: int = 250,
               overlap: int = 50) -> list[Chunk]:
    """Use half-open word offsets in normalized text, not source-page offsets."""
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError("Require size > 0 and 0 <= overlap < size.")
    words = text.split()
    chunks = []
    for start in range(0, len(words), size - overlap):
        end = min(start + size, len(words))
        chunks.append(Chunk(document_id, len(chunks), start, end,
                            " ".join(words[start:end])))
        if end == len(words):
            break
    return chunks


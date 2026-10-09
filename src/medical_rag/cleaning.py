"""Conservative baseline cleaning; retain raw text separately."""
import re

def normalize_whitespace(text: str) -> str:
    """Collapse whitespace without changing punctuation or letter case."""
    return re.sub(r"\s+", " ", text).strip()


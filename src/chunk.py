import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np
from nltk.tokenize import PunktTokenizer
from sentence_transformers import SentenceTransformer

from embed import MODEL_NAME

CATALOG = Path("data/documents.csv")
PROCESSED_DIR = Path("data/processed")
CHUNKS_DIR = Path("data/chunks")
SPLIT_REPORT = Path("reports/split_safety.csv")

# the chunking methods we compare (sizes in words)
STRATEGIES = {
    "fixed_200": {"size": 200, "overlap": 0},
    "fixed_300": {"size": 300, "overlap": 0},
    "fixed_200_overlap_50": {"size": 200, "overlap": 50},
    "section": {"size": 300, "overlap": 0},   # size = max, longer sections get cut
    "sentence": {"size": 200, "overlap": 0},  # size = max, whole sentences only
    "paragraph": {"size": 200, "overlap": 0}, # size = max, whole paragraphs only
    "semantic": {"size": 200, "overlap": 0},  # size = max, cut where the topic changes
}

# a section shorter than this is joined with the next one (e.g. a lone chapter title)
MIN_SECTION = 20

# a chapter heading size must be used on at least this many pages
# (the big cover title only sits on the cover and maybe the inside title page)
MIN_CHAPTER_PAGES = 3

# semantic: the biggest 5% of meaning jumps between sentences become cuts (LangChain default)
BREAK_PERCENTILE = 95

# nltk's english sentence rules (from punkt_tab)
SENTENCES = PunktTokenizer("english")

def read_words(doc):
    headings = {" ".join(title.split()) for level, title, page in doc["toc"]}
    # pdfs: headings found by font size, other files: their own headings (h1-h3, field names)
    outline = doc.get("headings") or doc["toc"]
    # chapters = highest heading level spread over several pages
    pages_per_level = Counter(level for level, page in {(level, page) for level, title, page in outline})
    top = min((level for level, n in pages_per_level.items() if n >= MIN_CHAPTER_PAGES), default=None)
    # one-page files (web pages, api answers) or no such level: every heading counts
    chapters = {" ".join(title.split()) for level, title, page in outline if top is None or level == top}
    words = []
    section = None
    chapter = None
    last_was_chapter = False
    new_paragraph = True
    for p in doc["pages"]:
        for line in p["text"].split("\n"):
            # empty line = end of a paragraph
            if not line.strip():
                new_paragraph = True
                last_was_chapter = False
                continue
            is_heading = line in headings
            # remember the last real heading, not just numbers like "1.2.3"
            if is_heading and any(c.isalpha() for c in line):
                section = line
            if line in chapters:
                # a long chapter title wraps over 2 lines, glue them back together
                chapter = f"{chapter} {line}" if last_was_chapter else line
            last_was_chapter = line in chapters
            for i, w in enumerate(line.split()):
                words.append({"word": w, "page": p["page"], "section": section, "chapter": chapter,
                              "new_heading": is_heading and i == 0,
                              "new_line": i == 0,
                              "new_paragraph": new_paragraph and i == 0})
            new_paragraph = False
    return words

def fixed_chunks(words, size, overlap):
    chunks = []
    step = size - overlap
    for start in range(0, len(words), step):
        chunks.append(words[start:start + size])
        if start + size >= len(words):
            break
    return chunks

def section_chunks(words, max_size):
    sections = [[]]
    for w in words:
        if w["new_heading"] and len(sections[-1]) >= MIN_SECTION:
            sections.append([])
        sections[-1].append(w)
    chunks = []
    for s in sections:
        if len(s) > max_size:
            # long section: cut between paragraphs, so a recommendation stays whole
            chunks.extend(pack(split_paragraphs(s), max_size))
        elif s:
            chunks.append(s)
    return chunks

def split_sentences(words):
    text = " ".join(w["word"] for w in words)
    # where each word starts in that text
    starts = []
    position = 0
    for w in words:
        starts.append(position)
        position += len(w["word"]) + 1
    # nltk gives (start, end) of each sentence, a word goes with the sentence it starts in
    sentences = []
    i = 0
    for start, end in SENTENCES.span_tokenize(text):
        sentence = []
        while i < len(words) and starts[i] < end:
            sentence.append(words[i])
            i += 1
        sentences.append(sentence)
    return sentences

def split_paragraphs(words):
    # web pages and api answers have no empty lines, there each line is a paragraph
    starts = "new_paragraph" if sum(w["new_paragraph"] for w in words) > 1 else "new_line"
    paragraphs = []
    for w in words:
        if w[starts] or not paragraphs:
            paragraphs.append([])
        paragraphs[-1].append(w)
    return paragraphs

def pack(pieces, max_size):
    # fill a chunk with whole pieces until the next one doesn't fit
    chunks = []
    current = []
    for piece in pieces:
        if len(piece) > max_size:
            # one piece longer than a whole chunk, cut it like fixed
            if current:
                chunks.append(current)
                current = []
            chunks.extend(fixed_chunks(piece, max_size, 0))
        elif len(current) + len(piece) > max_size:
            chunks.append(current)
            current = list(piece)
        else:
            current.extend(piece)
    if current:
        chunks.append(current)
    return chunks

def semantic_chunks(words, max_size, model):
    sentences = [s for s in split_sentences(words) if s]
    if len(sentences) < 2:
        return pack(sentences, max_size)
    vectors = model.encode([" ".join(w["word"] for w in s) for s in sentences],
                           normalize_embeddings=True)
    # how far apart in meaning each sentence is from the next one (0 = same meaning)
    jumps = 1 - (vectors[:-1] * vectors[1:]).sum(axis=1)
    limit = np.percentile(jumps, BREAK_PERCENTILE)
    topics = [[sentences[0]]]
    for sentence, jump in zip(sentences[1:], jumps):
        if jump > limit:
            topics.append([])
        topics[-1].append(sentence)
    # pack sentences inside each topic, a chunk never crosses a topic change
    chunks = []
    for topic in topics:
        chunks.extend(pack(topic, max_size))
    return chunks

def table_chunks(doc):
    # one passage per table, a table is never cut
    return [[{"word": w, "page": t["page"], "section": "Table", "chapter": "table"} for w in t["text"].split()]
            for t in doc.get("tables", []) if t["text"].strip()]

def make_chunks(words, strategy, settings, model):
    if strategy == "section":
        return section_chunks(words, settings["size"])
    if strategy == "sentence":
        return pack(split_sentences(words), settings["size"])
    if strategy == "paragraph":
        return pack(split_paragraphs(words), settings["size"])
    if strategy == "semantic":
        return semantic_chunks(words, settings["size"], model)
    return fixed_chunks(words, settings["size"], settings["overlap"])

def count_split(words, chunks):
    # a paragraph is safe if at least one chunk holds all of it
    paragraphs = split_paragraphs(words)
    number = {}
    for n, paragraph in enumerate(paragraphs):
        for w in paragraph:
            number[id(w)] = n
    whole = set()
    for chunk in chunks:
        counts = Counter(number[id(w)] for w in chunk)
        whole |= {n for n, c in counts.items() if c == len(paragraphs[n])}
    return len(paragraphs), len(paragraphs) - len(whole)

def load_catalog():
    with open(CATALOG, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))

if __name__ == "__main__":
    catalog = load_catalog()
    model = SentenceTransformer(MODEL_NAME)
    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
    safety = []
    for strategy, settings in STRATEGIES.items():
        total = 0
        paragraphs = 0
        split = 0
        with open(CHUNKS_DIR / f"{strategy}.jsonl", "w", encoding="utf-8") as out:
            for row in catalog:
                path = PROCESSED_DIR / row["doc_id"] / f"v{row['version']}.json"
                doc = json.loads(path.read_text(encoding="utf-8"))
                words = read_words(doc)
                chunks = make_chunks(words, strategy, settings, model)
                # only the versions search uses
                if row["status"] == "current":
                    p, s = count_split(words, chunks)
                    paragraphs += p
                    split += s
                # tables come last, after the split count (it only looks at running text)
                chunks += table_chunks(doc)
                for i, chunk in enumerate(chunks, start=1):
                    record = {
                        "chunk_id": f"{row['doc_id']}_v{row['version']}_{i:04d}",
                        "doc_id": row["doc_id"],
                        "version": row["version"],
                        "status": row["status"],
                        "title": row["title"],
                        "publisher": row["publisher"],
                        "topic": row["topic"],
                        "language": doc.get("language", "unknown"),
                        "published": row["published"],
                        "last_updated": row["last_updated"],
                        "page_start": chunk[0]["page"],
                        "page_end": chunk[-1]["page"],
                        "section": chunk[0]["section"],
                        # the chapter most of the chunk's words are in
                        "section_type": Counter(w["chapter"] for w in chunk).most_common(1)[0][0],
                        "text": " ".join(w["word"] for w in chunk),
                    }
                    out.write(json.dumps(record, ensure_ascii=False) + "\n")
                total += len(chunks)
        safety.append({"strategy": strategy, "paragraphs": paragraphs, "split": split,
                       "split_pct": round(100 * split / paragraphs, 1)})
        print(f"{strategy}: {total} chunks, {split} of {paragraphs} paragraphs split")

    SPLIT_REPORT.parent.mkdir(exist_ok=True)
    with open(SPLIT_REPORT, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=safety[0].keys())
        writer.writeheader()
        writer.writerows(safety)
    print(f"saved {SPLIT_REPORT}")
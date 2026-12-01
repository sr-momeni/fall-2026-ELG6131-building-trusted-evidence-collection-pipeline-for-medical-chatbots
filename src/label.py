import gzip
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date
from pathlib import Path

import requests
from nltk.corpus import stopwords

CHUNKS_DIR = Path("data/chunks")
MESH_DIR = Path("data/raw/mesh")
# official MeSH file from the US National Library of Medicine, one new file every year
MESH_URL = "https://nlmpubs.nlm.nih.gov/projects/mesh/MESH_FILES/xmlmesh/desc{year}.gz"

# a term found in more than half of all chunks says nothing (e.g. "Adult", "Risk")
MAX_SHARE = 0.5
# shorter terms are mostly letter codes that clash with normal words
MIN_LETTERS = 4
# longest term we look for, in words
MAX_WORDS = 6
# MeSH groups about medical content: A body parts, C diseases, D drugs, E tests and treatments,
# F mind and behaviour, G body processes. The others are people, places, document types ("Patients", "Guideline")
TOPIC_GROUPS = ("A", "C", "D", "E", "F", "G")


def download_mesh():
    # next year's file comes out in november, so try that first
    for year in (date.today().year + 1, date.today().year, date.today().year - 1):
        path = MESH_DIR / f"desc{year}.gz"
        if path.exists():
            return path
        with requests.get(MESH_URL.format(year=year), stream=True, timeout=300) as response:
            # the server unzips on the way, so we get the xml itself (or a web page if the year isn't out yet)
            parts = response.iter_content(chunk_size=1024 * 1024)
            first = next(parts, b"")
            if not (response.ok and first.startswith(b"<?xml")):
                continue
            MESH_DIR.mkdir(parents=True, exist_ok=True)
            # zip it again while saving, the plain xml is about 300 MB
            with gzip.open(path, "wb") as f:
                f.write(first)
                for part in parts:
                    f.write(part)
        print(f"downloaded {path}")
        return path
    raise SystemExit("could not download the MeSH file")


def read_mesh(path):
    # one <DescriptorRecord> per term: main name, all its other names, places in the tree
    records = []
    with gzip.open(path) as f:
        # read record by record, the whole file is too big to load at once
        for _, el in ET.iterparse(f):
            if el.tag == "DescriptorRecord":
                records.append({
                    "heading": el.findtext("DescriptorName/String"),
                    "names": [s.text for s in el.iterfind("ConceptList/Concept/TermList/Term/String")],
                    "trees": [t.text for t in el.iterfind("TreeNumberList/TreeNumber")],
                    # what a drug does, e.g. Metformin -> Hypoglycemic Agents
                    "actions": [s.text for s in el.iterfind(
                        "PharmacologicalActionList/PharmacologicalAction/DescriptorReferredTo/DescriptorName/String")],
                })
                el.clear()
    return records


def words(text):
    # "ACE inhibitors" and "ACE Inhibitor" -> ["ace", "inhibitor"]
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in re.findall(r"[a-z0-9]+", text.lower())]


def names(term):
    # MeSH writes some names back to front: "Blood Pressure, High" -> also "High Blood Pressure"
    yield term
    if term.count(", ") == 1:
        first, second = term.split(", ")
        yield f"{second} {first}"


# everyday words like "will", "can", "all" (NLTK's English stop word list)
COMMON = {w for s in stopwords.words("english") for w in words(s)}


def build_lookup(records, groups=TOPIC_GROUPS):
    lookup = {}
    branch_names = {}
    for r in records:
        # tree numbers like "C14" (one part) are the big branches, e.g. Cardiovascular Diseases
        for number in r["trees"]:
            if "." not in number:
                branch_names[number] = r["heading"]
        trees = [n for n in r["trees"] if n.startswith(groups)]
        if not trees:
            continue
        for term in [r["heading"]] + r["names"]:
            for name in names(term):
                key = tuple(words(name))
                # "Volition" has the other name "will", but in a guideline "will" is just a normal word
                if all(w in COMMON for w in key):
                    continue
                if sum(len(w) for w in key) >= MIN_LETTERS and len(key) <= MAX_WORDS:
                    lookup.setdefault(key, (r["heading"], trees))
    return lookup, branch_names


def find_terms(text, lookup):
    # walk through the words, at each place take the longest term that matches
    tokens = words(text)
    found = []
    i = 0
    while i < len(tokens):
        for n in range(min(MAX_WORDS, len(tokens) - i), 0, -1):
            hit = lookup.get(tuple(tokens[i:i + n]))
            if hit:
                found.append(hit)
                i += n
                break
        else:
            i += 1
    return found


if __name__ == "__main__":
    lookup, branch_names = build_lookup(read_mesh(download_mesh()))
    print(f"{len(lookup)} MeSH names loaded")

    for path in sorted(CHUNKS_DIR.glob("*.jsonl")):
        chunks = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        found = [find_terms(c["text"], lookup) for c in chunks]
        # how many chunks each term is in
        spread = Counter(heading for hits in found for heading in {h for h, mn in hits})
        too_common = {h for h, n in spread.items() if n > MAX_SHARE * len(chunks)}

        for chunk, hits in zip(chunks, found):
            kept = {h: mn for h, mn in hits if h not in too_common}
            chunk["mesh_terms"] = sorted(kept)
            # "C14.907.489" -> branch "C14" -> "Cardiovascular Diseases"
            chunk["mesh_branches"] = sorted({branch_names.get(n.split(".")[0], n.split(".")[0])
                                             for mn in kept.values() for n in mn})

        with open(path, "w", encoding="utf-8") as out:
            for chunk in chunks:
                out.write(json.dumps(chunk, ensure_ascii=False) + "\n")
        labelled = sum(1 for c in chunks if c["mesh_terms"])
        print(f"{path.stem}: {labelled} of {len(chunks)} chunks have MeSH terms, "
              f"{len(too_common)} too common terms dropped")
import csv
import json
import re
from pathlib import Path

import yaml

from label import CHUNKS_DIR, build_lookup, download_mesh, find_terms, read_mesh

TAXONOMY = Path("configs/taxonomy.yaml")
LABELLED = Path("data/labelled_chunks.csv")
# the reference dataset is made from the chunks the app searches
REFERENCE = "section"
# people (M) and health care (N) count here too, not only the medical groups
ALL_GROUPS = tuple("ABCDEFGHIJKLMNVZ")
LEVELS = ["domains", "subcategories", "specialties", "age_groups"]


def tree_numbers(entries, trees):
    # "Child" -> its tree numbers, "C" or "C14" is already a tree number
    found = []
    for entry in entries:
        if re.fullmatch(r"[A-Z]\d*(\.\d+)*", entry):
            found.append(entry)
        elif entry in trees:
            found += trees[entry]
        else:
            print(f"{TAXONOMY}: '{entry}' is not a MeSH heading, skipped")
    return found


def under(numbers, roots):
    # C14.907.489 is under C14 and under C, but not under C1
    return any(n == r or n.startswith(r + ".") or (len(r) == 1 and n.startswith(r)) for n in numbers for r in roots)


def classify(headings, places, rules):
    labels = {}
    for level in LEVELS:
        labels[level] = sorted(name for name, roots in rules[level].items()
                               if any(under(places[h], roots) for h in headings))
    if not labels["domains"]:
        labels["domains"] = ["general medicine"]
    ages = {h for h in headings if under(places[h], [r for roots in rules["age_groups"].values() for r in roots])}
    # the root itself (Persons) says nothing about who the passage is for
    labels["populations"] = sorted(h for h in headings if under(places[h], rules["population_root"])
                                   and h not in ages and places[h] != rules["population_root"])
    return labels


def clinical_tags(chunk, rules):
    # heading + text, e.g. heading "Contraindications" or text "Offer metformin..."
    text = f"{chunk.get('section', '')} {chunk['text']}".lower()
    # "[see Indications and Usage (1)]" only points to another part
    text = re.sub(r"\[see [^\]]*\]", " ", text)
    return sorted(tag for tag, keywords in rules.items()
                  if any(re.search(r"\b" + re.escape(k) + r"\b", text) for k in keywords))


if __name__ == "__main__":
    records = read_mesh(download_mesh())
    lookup, _ = build_lookup(records, groups=ALL_GROUPS)
    trees = {r["heading"]: r["trees"] for r in records}
    # a drug's own place in the tree plus the places of what it does
    places = {r["heading"]: r["trees"] + [n for a in r["actions"] for n in trees.get(a, [])] for r in records}

    config = yaml.safe_load(TAXONOMY.read_text(encoding="utf-8"))
    rules = {level: {name: tree_numbers(entries, trees) for name, entries in config[level].items()} for level in LEVELS}
    rules["population_root"] = tree_numbers([config["population_root"]], trees)

    reference = []
    for path in sorted(CHUNKS_DIR.glob("*.jsonl")):
        chunks = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        for chunk in chunks:
            headings = {h for h, mn in find_terms(chunk["text"], lookup)}
            chunk.update(classify(headings, places, rules))
            chunk["clinical_tags"] = clinical_tags(chunk, config["clinical_tags"])
        with open(path, "w", encoding="utf-8") as out:
            for chunk in chunks:
                out.write(json.dumps(chunk, ensure_ascii=False) + "\n")
        print(f"{path.stem}: {len(chunks)} chunks labelled")
        if path.stem == REFERENCE:
            reference = [c for c in chunks if c["status"] == "current"]

    # labelled reference dataset: one row per passage, lists joined with "; "
    columns = ["chunk_id", "doc_id", "title", "language", "section_type", "mesh_terms"] + LEVELS + ["populations", "clinical_tags", "text"]
    with open(LABELLED, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for c in reference:
            writer.writerow({k: "; ".join(v) if isinstance(v, list) else v for k, v in c.items()})
    print(f"saved {LABELLED}")
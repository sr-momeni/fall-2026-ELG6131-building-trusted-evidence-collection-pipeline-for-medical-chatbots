from chunk import count_split, section_chunks, table_chunks


def word(w, new_paragraph=False):
    return {"word": w, "page": 1, "section": "1.4 Treatment", "chapter": "Recommendations",
            "new_heading": False, "new_line": new_paragraph, "new_paragraph": new_paragraph}


def paragraph(n_words):
    return [word("offer", new_paragraph=True)] + [word("arb") for _ in range(n_words - 1)]


def test_long_section_is_cut_between_paragraphs():
    # one section, three recommendations of 120 words, max 300 per chunk
    words = paragraph(120) + paragraph(120) + paragraph(120)
    chunks = section_chunks(words, 300)
    assert [len(c) for c in chunks] == [240, 120]
    assert count_split(words, chunks) == (3, 0)


def test_table_is_one_passage():
    doc = {"tables": [{"page": 7, "text": "| Drug | Dose |\n|---|---|\n| Amlodipine | 5 mg |"}]}
    chunks = table_chunks(doc)
    assert len(chunks) == 1
    assert " ".join(w["word"] for w in chunks[0]) == "| Drug | Dose | |---|---| | Amlodipine | 5 mg |"
    assert chunks[0][0]["page"] == 7 and chunks[0][0]["chapter"] == "table"
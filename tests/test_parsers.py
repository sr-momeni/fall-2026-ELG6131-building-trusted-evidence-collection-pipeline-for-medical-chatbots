import pymupdf

from parsers import is_contents, read_csv, read_html, read_json, read_pdf, read_txt, read_xml, table_text

ROWS = [["Drug", "Starting dose", "Maximum dose"], ["Amlodipine", "5 mg", "10 mg"], ["Ramipril", "2.5 mg", "10 mg"]]
TABLE = ("| Drug | Starting dose | Maximum dose |\n|---|---|---|\n"
         "| Amlodipine | 5 mg | 10 mg |\n| Ramipril | 2.5 mg | 10 mg |")


def test_rows_become_markdown():
    assert table_text(ROWS) == TABLE


def test_pdf_table_is_read_as_rows(tmp_path):
    # small pdf: a sentence, a table drawn with lines, a sentence
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 100), "Offer an ACE inhibitor or an ARB.", fontsize=10)
    x, y = [72, 200, 330, 460], [130, 150, 170, 190]
    for xi in x:
        page.draw_line((xi, y[0]), (xi, y[-1]))
    for yi in y:
        page.draw_line((x[0], yi), (x[-1], yi))
    for r, row in enumerate(ROWS):
        for c, cell in enumerate(row):
            page.insert_text((x[c] + 4, y[r] + 14), cell, fontsize=10)
    page.insert_text((72, 300), "Review treatment after 4 weeks.", fontsize=10)
    pdf.save(tmp_path / "test.pdf")

    result = read_pdf(tmp_path / "test.pdf")

    assert result["tables"] == [{"page": 1, "text": TABLE}]
    # the running text keeps everything, the table is an extra clean copy
    assert "Review treatment" in result["pages"][0]["text"]
    assert "Amlodipine" in result["pages"][0]["text"]


def test_contents_page_is_not_a_table():
    assert is_contents([["Acknowledgements", "v"], ["1 Introduction", "1"], ["2 Methods", "3"]])
    # a long title wrapped onto a second row
    assert is_contents([["3.2 Laboratory testing before and during", ""], ["pharmacological treatment", "8"]])
    assert not is_contents(ROWS)


def test_every_file_type_gives_the_same_shape(tmp_path):
    files = {
        "page.html": "<html><nav>Home | Contact</nav><main><h1>Hypertension</h1>"
                     "<p>Offer an ACE inhibitor to adults with hypertension.</p></main></html>",
        "label.json": '{"dosage_and_administration": ["Offer an ACE inhibitor to adults with hypertension."]}',
        "topic.xml": "<feed><summary>Offer an ACE inhibitor to adults with hypertension.</summary></feed>",
        "drugs.csv": "drug,advice\nramipril,Offer an ACE inhibitor to adults with hypertension.\n",
        "notes.txt": "Offer an ACE inhibitor to adults with hypertension.\n",
    }
    readers = {".html": read_html, ".json": read_json, ".xml": read_xml, ".csv": read_csv, ".txt": read_txt}
    for name, content in files.items():
        path = tmp_path / name
        path.write_text(content, encoding="utf-8")
        result = readers[path.suffix](path)
        # same plate for every type: pages with page numbers and text, plus a toc
        assert result["pages"][0]["page"] == 1, name
        assert "Offer an ACE inhibitor" in result["pages"][0]["text"], name
        assert isinstance(result["toc"], list), name
    # menus are not content
    assert "Contact" not in read_html(tmp_path / "page.html")["pages"][0]["text"]
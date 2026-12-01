import pymupdf
from bs4 import BeautifulSoup

from describe_sources import evidence_type, find_authors, find_identifiers, find_language

TYPES = {
    "fact sheet": {"keywords": ["fact sheet", "fact-sheet"], "audience": "public", "use": "patient education"},
    "clinical guideline": {"keywords": ["guideline", "guidance"], "audience": "clinicians", "use": "clinical decisions"},
}
NO_PAGE = BeautifulSoup("", "html.parser")


def test_fact_sheet_found_from_link():
    name, kind = evidence_type("ارتفاع ضغط الدم", "https://www.who.int/ar/news-room/fact-sheets/detail/hypertension", TYPES)
    assert name == "fact sheet"
    assert kind["audience"] == "public"


def test_guideline_found_from_link():
    name, kind = evidence_type("Hypertension in adults", "https://www.nice.org.uk/guidance/ng136", TYPES)
    assert name == "clinical guideline"


def test_nothing_matches_is_unknown():
    name, kind = evidence_type("Some podcast", "https://example.com/episode/12", TYPES)
    assert (name, kind["audience"]) == ("unknown", "unknown")


def test_language():
    assert find_language("Offer an ACE inhibitor or an ARB to adults starting step 1 treatment") == "en"
    assert find_language("ارتفاع ضغط الدم حالة خطيرة تزيد من خطر الإصابة بأمراض القلب") == "ar"
    assert find_language("   ") == "unknown"


def test_authors_from_pdf_properties(tmp_path):
    pdf = pymupdf.open()
    pdf.new_page()
    pdf.set_metadata({"author": "World Health Organization"})
    pdf.save(tmp_path / "v1.pdf")
    assert find_authors(tmp_path / "v1.pdf", NO_PAGE) == "World Health Organization"


def test_authors_from_web_page(tmp_path):
    page = BeautifulSoup('<meta name="citation_author" content="Smith J"><meta name="citation_author" content="Lee K">',
                         "html.parser")
    assert find_authors(tmp_path / "v1.html", page) == "Smith J; Lee K"
    # nothing stored -> empty, describe_sources then uses the organisation
    assert find_authors(tmp_path / "v1.json", NO_PAGE) == ""


def test_identifiers():
    text = "ISBN 978-92-4-003398-6 (electronic version) ... ISBN 978-92-4-003398-6"
    assert find_identifiers(text, text, NO_PAGE) == "ISBN 978-92-4-003398-6"
    # a DOI at the start is the document's own, one only in the reference list is not
    front = "Published 2021. doi: 10.1000/abc123."
    assert find_identifiers(front + " refs doi:10.9999/other", front, NO_PAGE) == "DOI 10.1000/abc123"
    assert find_identifiers("Offer an ARB.", "Offer an ARB.", NO_PAGE) == "none found"
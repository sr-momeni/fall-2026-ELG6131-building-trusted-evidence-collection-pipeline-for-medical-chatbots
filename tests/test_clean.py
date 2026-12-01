import yaml

from clean import count_list_items, find_references, standardize

RULES = yaml.safe_load(open("configs/normalize.yaml", encoding="utf-8"))


def test_bullets_become_dashes():
    assert standardize("• Offer an ACE inhibitor\n▪ Review after 4 weeks", RULES) == \
        "- Offer an ACE inhibitor\n- Review after 4 weeks"
    # pdfs often put the bullet alone on its line
    assert standardize("•\nOffer an ARB", RULES) == "- Offer an ARB"
    # a bullet inside a sentence stays
    assert standardize("BP · mmHg", RULES) == "BP · mmHg"


def test_list_items_are_counted():
    pages = [{"page": 1, "text": "Treatment:\n- Offer an ACE inhibitor\n- Review after 4 weeks"}]
    assert count_list_items(pages) == 2


def test_references_after_heading():
    pages = [
        {"page": 1, "text": "Recommendations\nOffer an ACE inhibitor to adults with hypertension."},
        {"page": 9, "text": "References\n1. Smith J. Blood pressure in adults. Lancet. 2020.\n"
                            "2. Lee K. Salt and blood pressure. BMJ. 2019.\n\nAnnex 1\nSearch strategy for the review"},
    ]
    refs = find_references(pages, headings={"Recommendations", "References", "Annex 1"})
    # the annex after the list is not a reference
    assert refs == ["Smith J. Blood pressure in adults. Lancet. 2020.", "Lee K. Salt and blood pressure. BMJ. 2019."]


def test_no_references_heading():
    pages = [{"page": 1, "text": "Offer an ACE inhibitor to adults with hypertension."}]
    assert find_references(pages, headings=set()) == []
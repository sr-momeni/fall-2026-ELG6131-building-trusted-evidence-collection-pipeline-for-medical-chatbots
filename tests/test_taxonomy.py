import yaml

from taxonomy import classify, clinical_tags, tree_numbers, under

TREES = {"Hypertension": ["C14.907.489"], "Metformin": ["D02.078.370.141.450"],
         "Hypoglycemic Agents": ["D27.505.954.427.700"], "Child": ["M01.060.406"],
         "Pregnant People": ["M01.774"], "Persons": ["M01"], "Pharmacologic Actions": ["D27.505"],
         "Cardiovascular Diseases": ["C14"]}
# Metformin also counts under what it does
PLACES = dict(TREES, Metformin=TREES["Metformin"] + TREES["Hypoglycemic Agents"])
RULES = {
    "domains": {"pediatrics": ["M01.060.406"]},
    "subcategories": {"diseases": ["C"], "medications": ["D27.505"]},
    "specialties": {"cardiology": ["C14"]},
    "age_groups": {"children": ["M01.060.406"]},
    "population_root": ["M01"],
}


def test_heading_names_become_tree_numbers():
    assert tree_numbers(["Cardiovascular Diseases", "C"], TREES) == ["C14", "C"]


def test_under_follows_the_tree():
    assert under(["C14.907.489"], ["C14"])
    assert under(["C14.907.489"], ["C"])
    assert not under(["C14.907.489"], ["C1"])


def test_adult_passage_about_blood_pressure_drugs():
    labels = classify({"Hypertension", "Metformin", "Pregnant People"}, PLACES, RULES)
    assert labels == {"domains": ["general medicine"], "subcategories": ["diseases", "medications"],
                      "specialties": ["cardiology"], "age_groups": [], "populations": ["Pregnant People"]}


def test_child_passage_is_pediatrics_and_not_repeated_as_population():
    labels = classify({"Child", "Hypertension"}, PLACES, RULES)
    assert labels["domains"] == ["pediatrics"]
    assert labels["age_groups"] == ["children"]
    assert labels["populations"] == []


def test_persons_alone_is_not_a_population():
    labels = classify({"Persons", "Hypertension"}, PLACES, RULES)
    assert labels["populations"] == []


TAGS = {"recommendation": ["offer", "consider", "do not offer"],
        "contraindication": ["contraindicated", "contraindications"],
        "dosage": ["dose of", "mg daily"], "indication": ["indication", "indications"]}


def test_recommendation_with_dose():
    chunk = {"section": "1.6 Drug treatment", "text": "Offer metformin 500 mg daily as first-line treatment."}
    assert clinical_tags(chunk, TAGS) == ["dosage", "recommendation"]


def test_tag_from_heading_and_whole_words():
    chunk = {"section": "Contraindications", "text": "Severe renal impairment (eGFR below 30)."}
    assert clinical_tags(chunk, TAGS) == ["contraindication"]
    # "Considerations" is not "consider"
    assert clinical_tags({"text": "See Clinical Considerations for pregnancy."}, TAGS) == []


def test_cross_reference_is_ignored():
    chunk = {"text": "Lactic acidosis has been reported [see Indications and Usage (1)]."}
    assert clinical_tags(chunk, TAGS) == []


def test_evidence_summary_tag_from_config():
    rules = yaml.safe_load(open("configs/taxonomy.yaml", encoding="utf-8"))["clinical_tags"]
    chunk = {"section": "Summary of evidence", "text": "Twelve trials compared ACE inhibitors with placebo."}
    assert "evidence summary" in clinical_tags(chunk, rules)
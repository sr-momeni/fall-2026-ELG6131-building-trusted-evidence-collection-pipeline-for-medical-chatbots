# Metadata dictionary

Every field in our data files: what it means, an example, and which script fills it.
Required = `yes`: the field must never be empty.
`tests/test_metadata.py` checks that this page and the real files have the same fields, and that no required field is empty.

## Chunks (`data/chunks/<strategy>.jsonl`)

One line per passage. Same fields for all 7 chunking strategies.
`data/labelled_chunks.csv` is the labelled reference dataset: the current `section` passages with the label fields below (lists joined with `; `).

| Field | Meaning | Example | Filled by | Required |
|---|---|---|---|---|
| `chunk_id` | unique id of the passage: document, version, number | `nice_ng28_v2_0042` | chunk.py | yes |
| `doc_id` | which source it comes from | `nice_ng28` | configs/sources.yaml | yes |
| `version` | which saved copy of the source (new copy when the file changes) | `2` | ingest.py | yes |
| `status` | `current` = newest copy, `superseded` = older copy | `current` | ingest.py | yes |
| `title` | title of the source | `Type 2 diabetes in adults: management` | ingest.py (from the web page) | yes |
| `publisher` | website the source comes from | `nice.org.uk` | ingest.py | yes |
| `topic` | medical topic | `type2_diabetes` | configs/sources.yaml | yes |
| `language` | language of the text | `en` | clean.py (langdetect) | yes |
| `published` | first publication date | `2015-12-02` | ingest.py (htmldate) |  |
| `last_updated` | last update date | `2022-06-29` | ingest.py (htmldate) |  |
| `page_start` | first page of the passage | `13` | chunk.py | yes |
| `page_end` | last page of the passage | `13` | chunk.py | yes |
| `section` | heading just above the passage | `1.6 Drug treatment` | chunk.py |  |
| `section_type` | chapter most of the passage is in | `Recommendations` | chunk.py |  |
| `text` | the passage itself | `Offer standard-release metformin as the first-line treatment...` | chunk.py | yes |
| `mesh_terms` | medical terms found in the text (MeSH) | `["Diabetes Mellitus, Type 2", "Metformin"]` | label.py |  |
| `mesh_branches` | big MeSH groups of those terms | `["Endocrine System Diseases", "Heterocyclic Compounds"]` | label.py |  |
| `domains` | first taxonomy level (configs/taxonomy.yaml), `general medicine` if none fits | `["prevention"]` | taxonomy.py | yes |
| `subcategories` | second level: diseases, symptoms, diagnostic tests, treatments, medications, risk factors, preventive measures | `["diseases", "medications"]` | taxonomy.py |  |
| `specialties` | medical specialty from the disease branch | `["endocrinology", "metabolism and nutrition"]` | taxonomy.py |  |
| `age_groups` | ages the passage talks about | `["adults", "older adults"]` | taxonomy.py |  |
| `populations` | other groups of people named in the passage (MeSH Persons) | `["Pregnant People"]` | taxonomy.py |  |
| `clinical_tags` | kind of clinical content, from words in heading or text (configs/taxonomy.yaml): recommendation, warning, contraindication, dosage, indication, evidence summary | `["dosage", "recommendation"]` | taxonomy.py |  |

## Documents (`data/documents.csv`)

One row per saved copy of a source.

| Field | Meaning | Example | Filled by | Required |
|---|---|---|---|---|
| `doc_id` | which source | `nice_ng136` | configs/sources.yaml | yes |
| `version` | copy number | `1` | ingest.py | yes |
| `title` | title of the source | `Hypertension in adults: diagnosis and management` | ingest.py | yes |
| `publisher` | website it comes from | `nice.org.uk` | ingest.py | yes |
| `topic` | medical topic | `hypertension` | configs/sources.yaml | yes |
| `published` | first publication date | `2019-08-28` | ingest.py |  |
| `last_updated` | last update date | `2026-02-26` | ingest.py |  |
| `page_url` | web page of the source | `https://www.nice.org.uk/guidance/ng136` | configs/sources.yaml | yes |
| `pdf_url` | link of the file we downloaded (empty for direct files) | `https://www.nice.org.uk/guidance/ng136/resources/...` | ingest.py |  |
| `file` | where the copy is saved | `data/raw/nice_ng136/v1.pdf` | ingest.py | yes |
| `sha256` | fingerprint of the file, changes when the file changes | `3f8255bf...` | ingest.py | yes |
| `downloaded` | date we downloaded this copy | `2026-10-25` | ingest.py | yes |
| `status` | `current` or `superseded` | `superseded` | ingest.py | yes |

## Source info (`data/sources_info.csv`)

One row per saved copy, the source attributes from the prof's list.

| Field | Meaning | Example | Filled by | Required |
|---|---|---|---|---|
| `doc_id` | which source | `nice_ng136` | describe_sources.py | yes |
| `version` | copy number | `1` | describe_sources.py |  |
| `authority` | organisation behind the source | `nice.org.uk` | describe_sources.py (read_pages.find_authority) | yes |
| `authors` | author stored in the file (PDF properties or the page's author tags); if none, the organisation | `World Health Organization` | describe_sources.py | yes |
| `identifiers` | standard ids found in the text: ISBN, DOI (`none found` if there are none) | `ISBN 978-92-4-003398-6` | describe_sources.py | yes |
| `coverage` | what the source covers (its title) | `Hypertension in adults: diagnosis and management` | describe_sources.py | yes |
| `language` | language of the source (langdetect; link-only sources: from the title) | `en` | describe_sources.py | yes |
| `evidence_type` | kind of document, from keywords in title or link (configs/taxonomy.yaml) | `clinical guideline` | describe_sources.py | yes |
| `intended_audience` | who it is written for, follows from the evidence type | `clinicians` | configs/taxonomy.yaml | yes |
| `intended_use` | what our system uses it for, follows from the evidence type | `clinical decisions` | configs/taxonomy.yaml | yes |
| `region` | where the advice applies | `UK` | configs/publishers.yaml | yes |
| `access_method` | how we get it | `web page + PDF` | describe_sources.py | yes |
| `licence` | copyright or licence found in the text | `© NICE 2026` | describe_sources.py | yes |
| `update_frequency` | how often the publisher updates | `reviews guidelines regularly, updates when evidence changes` | configs/publishers.yaml | yes |
| `allowed` | what we may do with it: `store_text`, `ask_first`, `link_only` | `store_text` | configs/publishers.yaml | yes |
| `sensitivity` | how private it is: `public` or `restricted` (health professionals only) | `public` | configs/publishers.yaml | yes |
| `access_level` | who may see it: licence first (`link_only`, `ask_first`), else the sensitivity. Roles in configs/access.yaml | `public` | describe_sources.py | yes |

## Links (`data/links.csv`)

Sources we may only point to (`allowed: link_only`). Their text is never downloaded or searched.

| Field | Meaning | Example | Filled by | Required |
|---|---|---|---|---|
| `doc_id` | which source | `esc_htn_2024` | configs/sources.yaml | yes |
| `title` | title of the source | `2024 ESC Guidelines for the Management of Elevated Blood Pressure and Hypertension` | ingest.py (from the web page) | yes |
| `publisher` | website it comes from | `escardio.org` | ingest.py | yes |
| `topic` | medical topic | `hypertension` | configs/sources.yaml | yes |
| `published` | first publication date | `2024-12-11` | ingest.py (htmldate) |  |
| `last_updated` | last update date | `2024-12-11` | ingest.py (htmldate) |  |
| `page_url` | where people can read it | `https://www.escardio.org/guidelines/...` | configs/sources.yaml | yes |
| `checked` | last date the title or dates changed | `2026-11-17` | ingest.py | yes |

## References (`data/references.csv`)

The reference list of each saved copy: every entry after a "References" or "Bibliography" heading.

| Field | Meaning | Example | Filled by | Required |
|---|---|---|---|---|
| `doc_id` | which source | `who_htn_2021` | clean.py | yes |
| `version` | copy number | `1` | clean.py | yes |
| `number` | position in the list | `12` | clean.py | yes |
| `reference` | the reference as printed | `Zhou B, et al. Worldwide trends in hypertension prevalence... Lancet. 2021.` | clean.py | yes |
# Final Presentation Brief: Trusted Evidence Collection for Medical Chatbots

ELG 6131 – e-Health, Fall 2026, University of Ottawa · Group 6 (Salar Momeni, Farnaz Shokri) · Professor: Dr. Ali Abbas

This brief is the source document for the final slides. Every number has a source file. Anything inferred or not verified is labelled as such.

---

## 0. Read this first: which data each number comes from

Two versions of the corpus exist, and they must not be mixed on a slide.

| Snapshot | What it is | Where it is | Used for |
|---|---|---|---|
| **A. Original snapshot** (commit `88f99de`; documents downloaded 2026-10-25 to 2026-11-17) | The corpus that produced every evaluation report | `reports/retrieval_results.csv`, `version_results.csv`, `metadata_results.csv`, `duplicates.csv`, `data/labelled_chunks.csv` | **All official results in sections 5–6** |
| **B. Rebuild** (documents downloaded again 2026-12-01) | Newer guideline versions (NICE NG136 v4, NG28 v2, NG238 v2, newer FDA/MedlinePlus/WHO-Arabic copies); search index rebuilt for the live demo | Raw files, chunks and index on the local disk only; the rebuilt catalog CSVs were committed on 2026-12-01 | **Live demo only** (section 9) and one demo check |

Consequences:
- Since the 2026-12-01 commits, `data/documents.csv`, `data/sources_info.csv`, `data/abbreviations.csv`, `data/audit_log.csv`, `reports/quality_report.csv` and `reports/split_safety.csv` on GitHub describe snapshot B. `reports/retrieval_results.csv`, `version_results.csv`, `metadata_results.csv` and `duplicates.csv` were **not** re-run, so they still describe snapshot A. **The repository and the dashboard therefore show a mix of A and B** (see section 9 for what to do).
- Inside snapshot A, `reports/metadata_results.csv` does not exactly match `reports/retrieval_results.csv`. For example, "vector only" fixed_200 has Hit@5 0.86 in the first and 0.84 in the second, and paragraph has 0.74 vs 0.72. So the metadata experiment was run on a slightly different chunk state. Present it as its own experiment and don't compare its numbers directly with the chunking table.
- The **LLM provider was changed from Anthropic Claude to Google Gemini on 2026-12-01** and this change is on GitHub `main`.

---

## 1. Project overview

**Problem.** General-purpose chatbots answer medical questions from unverifiable training data. They can't cite where an answer came from, and they can't tell a current guideline from an outdated one. In clinical settings, an answer based on a superseded recommendation is a safety risk.

**Objective.** Build and evaluate a pipeline that collects *only approved* medical sources, tracks their versions, cleans them and splits them into passages that keep their provenance (document, version, page, section). Then measure how preparation choices (chunking, metadata, version filtering) affect retrieval quality and safety.

**Research questions, as answered by the reports:**
1. Which chunking strategy retrieves the right evidence best? (`reports/retrieval_results.csv`)
2. How often does outdated guideline text reach the results, with and without version control? (`reports/version_results.csv`)
3. Does MeSH-based metadata filtering or boosting improve retrieval? (`reports/metadata_results.csv`)
4. How often does each chunking strategy split clinical paragraphs apart? (`reports/split_safety.csv`)

**Intended users.** Clinicians and other health professionals who need guideline-grounded answers with citations. The system has `public`, `clinician` and `admin` roles (`configs/access.yaml`). It is a research prototype, **not a clinical decision system**.

**Clinical domains covered.** Cardiometabolic care: hypertension, type 2 diabetes, lipids / cardiovascular risk (`configs/sources.yaml`, `topic` field).

**Contribution.**
- A reproducible, version-aware evidence pipeline: SHA-256 fingerprints, automatic current/superseded status, an audit log.
- A measured version-safety experiment: with an outdated NICE NG136 copy deliberately added to the library, **76–86% of benchmark questions received outdated text without the version filter, and 0% with it**.
- A side-by-side comparison of 7 chunking strategies on a 50-question benchmark with text-based evidence matching.
- A MeSH-grounded taxonomy and labelled reference dataset (824 passages).
- Licence-aware storage: store_text / ask_first / link_only, with role-based access control applied before any text reaches the user or the LLM.

**Potential benefits.** Traceable answers (guideline, version, page). Protection against outdated advice. A single curated library that can grow to institutional protocols. A basis for e-Hospital integration (section 10, future work only).

---

## 2. MVP vs. final implementation

> **Evidence limits.** The repository has **no saved midterm/MVP code, slides or results**. Git history has 4 commits:
> - `bded409` (2026-10-09) – Initial commit.
> - `c546aa2` (2026-10-09) – a research scaffold (`src/medical_rag/`) whose README says "Source connectors, PDF parsing, embeddings, vector indexing, and the end-to-end pipeline are **planned, not implemented**".
> - `c867626` (2026-11-11) – README update.
> - `88f99de` (2026-12-01) – the full current system.
>
> The timeline below is **reconstructed from download dates in `data/documents.csv` and `data/links.csv` and from code comments**. Please check it against your midterm slides before presenting it.

**Reconstructed timeline (from data timestamps):**
- 2026-10-09 – plan and scaffold only.
- 2026-10-25 – first 4 guideline PDFs downloaded (NICE NG136, WHO 2021, NICE NG28, NICE NG238).
- 2026-10-26 – old NICE NG136 copy from the web archive added (version-safety test).
- 2026-11-06 – second versions of NG136 and NG28 detected and recorded.
- 2026-11-17 – Arabic WHO fact sheet (HTML), FDA metformin label (JSON API), MedlinePlus (XML API) and ESC link-only source added; audit log starts. `docs/metadata_dictionary.md` describes `sources_info.csv` as "the source attributes from the prof's list".

| Aspect | Earlier state (inferred, verify) | Final state (verified in repo) |
|---|---|---|
| Sources | 4 English guideline PDFs + 1 archived copy | 9 configured sources: 7 publications + 1 archived copy stored as text, 1 link-only (`configs/sources.yaml`) |
| Formats | PDF | PDF, HTML, JSON (API), XML (API) used; CSV and TXT parsers implemented and tested but not used by any source (`src/parsers.py`) |
| Languages | English | English + Arabic, with detection and a language filter (`src/clean.py`, `src/search.py`) |
| Source metadata | Title, dates, URL | + authority, authors, ISBN/DOI, licence, evidence type, audience, intended use, region, access method, update frequency, access level (`data/sources_info.csv`) |
| Licence handling | – | store_text / ask_first / link_only per publisher (`configs/publishers.yaml`); ESC kept as link only |
| Access control | – | Role-based filter before results reach the user/LLM (`src/search.py:33-36`, `configs/access.yaml`) |
| Versioning | Version + current/superseded (2nd versions already on 2026-11-06) | + SHA-256 recovery checks, audit log (`src/ingest.py`, `data/audit_log.csv`) |
| Taxonomy / labels | – | MeSH-based taxonomy, 6 clinical tags, labelled reference dataset (`configs/taxonomy.yaml`, `src/label.py`, `src/taxonomy.py`) |
| Chunking | Unknown | 7 strategies compared (`src/chunk.py`) |
| Evaluation | Unknown | Hit@5, P@5, R@5, MRR, nDCG@5; version safety; MeSH filter/boost; split safety |
| Storage | Files | Files + optional SQLite export (`src/database.py`) |
| Dashboard | Unknown | Streamlit app with Library / Ask / Results tabs (`src/app.py`) |
| LLM | Anthropic Claude | Google Gemini `gemini-2.5-flash` (changed 2026-12-01) |
| Removed / replaced | Scaffold package `src/medical_rag/` | Replaced by the flat `src/*.py` pipeline in `88f99de` |

**Historical MVP results:** none are stored in the repository, so **no before/after numbers can be shown**. If your midterm slides contain numbers, label them "midterm (different corpus)" and don't put them in the same table as the final results.

---

## 3. Professor's 26 recommendations (Curated Medical Knowledge Base)

Status key: ✅ implemented with evidence · 🟡 partially implemented · ❌ not in repo. "Validation" names the automated test or report that checks it.

| # | Recommendation | Status | What we implemented | Files / functions | Validation | Remaining limitation |
|---|---|---|---|---|---|---|
| 1 | Inclusion/exclusion criteria | ✅ | 7 inclusion rules, 5 exclusion rules | `docs/source_criteria.md` | Manual (document) | Criteria applied by hand when adding sources |
| 2 | Initial approved source list | ✅ | 9 sources (NICE ×3, WHO ×2, FDA, MedlinePlus, ESC, archived NG136) | `configs/sources.yaml` | `tests/test_sources.py` (7) | Narrow domain (cardiometabolic) |
| 3 | Authority, coverage, language, update frequency, access method, intended use | ✅ | One row per document version, 17 attributes | `src/describe_sources.py`, `data/sources_info.csv`, `configs/publishers.yaml` | `tests/test_sources.py`, `tests/test_metadata.py::test_source_info_fields` | Update frequency is set by hand per publisher, not measured |
| 4 | Indexable vs permission vs link-only | ✅ | `allowed`: store_text / ask_first / link_only; ESC link-only (title + URL only) | `configs/publishers.yaml`, `src/ingest.py::ingest_link`, `data/links.csv` | `tests/test_links.py`, `tests/test_access.py::test_access_level_licence_comes_first` | No real source uses `ask_first` yet |
| 5 | Connectors: APIs, XML, repositories, webpages | 🟡 | FDA openFDA API (JSON), MedlinePlus Connect (XML), web pages + PDF download (NICE, WHO IRIS), Wayback Machine archive | `src/ingest.py::ingest_one`, `ingest_direct`, `src/read_pages.py` | `tests/test_ingest.py` (19) | No generic repository connector (e.g. PubMed / OAI-PMH) |
| 6 | Download and archive the initial corpus | ✅ | Raw files kept unedited per version, SHA-256, history never overwritten | `src/ingest.py`, `data/raw/` (not in git) | `tests/test_ingest.py` (recovery, history, corrupt PDF) | Raw files aren't in git, so historical PDFs can't be restored on a new machine (seen on 2026-12-01) |
| 7 | Common data structure | ✅ | Every parser returns `{pages, toc, headings, tables}` | `src/parsers.py` | `tests/test_parsers.py::test_every_file_type_gives_the_same_shape` | – |
| 8 | Parsers: PDF, HTML, XML, JSON, CSV, text | ✅ | All 6 | `src/parsers.py::read_pdf/read_html/read_xml/read_json/read_csv/read_txt` | `tests/test_parsers.py` | CSV and TXT are tested but not used by any real source |
| 9 | Extract titles, headings, tables, lists, references, dates, authors, identifiers | ✅ | Titles/dates from web pages (htmldate), headings by font size, PyMuPDF tables → Markdown, list items counted, 106 references (WHO), authors, ISBN/DOI | `src/parsers.py`, `src/clean.py::find_references`, `src/describe_sources.py` | `tests/test_parsers.py`, `tests/test_clean.py`, `tests/test_sources.py` | No `published` date for the FDA and MedlinePlus API answers (`reports/quality_report.csv`) |
| 10 | Remove navigation, repeated headers/footers | ✅ | Lines repeated on many pages removed; junk filter | `src/clean.py::find_repeated_lines`, `is_junk` | `reports/quality_report.csv` (lines_removed) | WHO copyright/contents pages survived as passages (seen in `data/labelled_chunks.csv`) |
| 11 | Normalize whitespace, encoding, punctuation, abbreviations, units, structure | ✅ | Unicode NFKC, quotes/dashes, bullets → "- ", units (mmHg, mg/dL, mmol/L), 89 abbreviations learned from the documents and expanded | `src/clean.py::standardize`, `expand_abbreviations`, `configs/normalize.yaml`, `data/abbreviations.csv` | `tests/test_clean.py` | Abbreviation expansion can make text longer (negative `removed_pct` for WHO) |
| 12 | Detect language, separate English/Arabic | ✅ | langdetect per document; language filter in search and dashboard | `src/clean.py::find_language`, `src/search.py:50-51` | `tests/test_search.py::test_language_filter_keeps_languages_apart` | Only 1 Arabic source; the embedding model (bge-small-en) is English-only, so Arabic retrieval quality isn't evaluated |
| 13 | Preserve clinical sections | ✅ | `section`, `section_type`, `clinical_tags` (recommendation, warning, contraindication, dosage, indication, evidence summary) | `src/chunk.py`, `src/taxonomy.py::clinical_tags`, `configs/taxonomy.yaml` | `tests/test_taxonomy.py` (tags) | Tags are keyword-based; 463/824 labelled passages have no tag |
| 14 | Compare fixed, sentence, paragraph, section, semantic chunking | ✅ | 7 strategies (3 fixed variants + 4 structure-aware) | `src/chunk.py::STRATEGIES`, `src/evaluate.py` | `reports/retrieval_results.csv` | Only averaged results saved (no per-question file) |
| 15 | Link chunk → document, section, table, source | 🟡 | chunk_id, doc_id, version, status, title, publisher, pages, section, section_type | `src/chunk.py:227-244` | `tests/test_metadata.py::test_chunk_fields` | Table chunks are labelled `section: "Table"` but have no table ID or caption |
| 16 | Keep recommendations/warnings/dosage with their context | 🟡 | Section and paragraph strategies cut only between paragraphs; tables never cut | `src/chunk.py::section_chunks`, `pack`, `table_chunks` | `reports/split_safety.csv`, `tests/test_chunk.py` | 1.5–12.7% of paragraphs are still split, depending on strategy |
| 17 | Normalized, segmented corpus | ✅ | `data/processed/`, `data/chunks/<strategy>.jsonl` | `src/clean.py`, `src/chunk.py` | Pipeline outputs | Not in git (rebuilt by scripts) |
| 18 | Domain taxonomy (general medicine, prevention, pediatrics, dentistry, medication safety, public health…) | ✅ | 5 domains + "general medicine" fallback, built on the MeSH tree | `configs/taxonomy.yaml`, `src/taxonomy.py::classify` | `tests/test_taxonomy.py` (9) | Corpus is cardiometabolic: 685/824 passages fall back to "general medicine" |
| 19 | Subcategories (diseases, symptoms, tests, treatments, medications, risk factors, preventive measures) | ✅ | All 7, from MeSH tree branches | `configs/taxonomy.yaml` | `tests/test_taxonomy.py` | – |
| 20 | Mandatory metadata fields | ✅ | Required fields per table documented | `docs/metadata_dictionary.md` | `tests/test_metadata.py` (7 tests; compares the document with the real files) | – |
| 21 | Topic, specialty, population, age group, language, evidence type, geography, audience | ✅ | Topic (config), specialty/age/population (MeSH), language (langdetect), evidence type/audience/use (keywords), region (publisher) | `src/label.py`, `src/taxonomy.py`, `src/describe_sources.py` | `tests/test_taxonomy.py`, `tests/test_sources.py` | Region and audience are per source, not per passage; population labels are noisy ("Patients", "Health Personnel") |
| 22 | Taxonomy, metadata dictionary, labelled reference dataset | ✅ | 824 labelled passages (current `section` chunks) | `configs/taxonomy.yaml`, `docs/metadata_dictionary.md`, `data/labelled_chunks.csv` | `tests/test_metadata.py` | Labels are automatic (MeSH matching), **not expert-annotated** |
| 23 | Storage architecture for originals, normalized text, chunks, metadata, audit | ✅ | raw → interim → processed → chunks → index; CSV metadata; audit log; SQLite export | `README.md` (folders), `src/database.py`, `data/audit_log.csv` | `tests/test_audit.py` (3), `tests/test_database.py` (1) | SQLite is an export only: no primary/foreign keys, not used by the app |
| 24 | Access restrictions by licence, sensitivity, user | 🟡 | Access level = licence first, then sensitivity; 3 roles | `src/describe_sources.py::access_level`, `src/search.py::visible`, `configs/access.yaml` | `tests/test_access.py` (3) | All real sources are `public`; restriction only shown with synthetic test data; no login / authentication |
| 25 | Corpus versions with alternative chunking + metadata strategies | ✅ | 7 chunk corpora × 3 retrieval modes (vector, MeSH filter, MeSH boost) | `src/chunk.py`, `src/metadata_check.py` | `reports/metadata_results.csv` | – |
| 26 | Final report | ❌ not in repo | – | – | – | Written report not found in the repository |

**Count:** 20 ✅, 4 🟡 (items 5, 15, 16, 24), 1 ❌ not in repo (26), out of 26 rows (the table also covers item 25). Present these as "addressed with evidence", not "fully solved".

**Most significant improvements made in response to the recommendations:** multi-format connectors (API JSON/XML, HTML, PDF, archive); bilingual handling; licence-aware link-only storage; role-based access control; the MeSH taxonomy with clinical tags and a labelled dataset; the documented metadata dictionary enforced by tests; and the audit log.

---

## 4. Final system architecture

**Used by the live app:** source registry → ingestion → parsing → cleaning → chunking → embeddings → FAISS → retrieval with filters → Gemini answer → citations → Streamlit.
**Offline / evaluation only:** `label.py`, `taxonomy.py` (MeSH labels), `evaluate.py`, `version_check.py`, `metadata_check.py`, `duplicates.py`, `find_evidence.py`.
**Optional export, not used by the app:** `database.py` → SQLite `data/corpus.db`.

| Component | Implementation | File |
|---|---|---|
| Source registry | YAML list of approved sources + per-publisher rules | `configs/sources.yaml`, `configs/publishers.yaml` |
| Ingestion | Downloads page → finds PDF link, or fetches API/HTML directly; link-only sources store title + URL | `src/ingest.py`, `src/read_pages.py` |
| Version management | SHA-256 per file; new hash → new version; newest = `current`, others `superseded`; audit log | `src/ingest.py::update_status`, `find_changes`, `write_audit` |
| Multi-format parsing | PDF (PyMuPDF + table finder), HTML (BeautifulSoup), XML, JSON, CSV, TXT → common shape | `src/parsers.py` |
| Text extraction | Page-by-page JSON | `src/extract.py` → `data/interim/` |
| Cleaning / normalization | Repeated header/footer removal, NFKC, punctuation, bullets, units, abbreviations, references, language | `src/clean.py`, `configs/normalize.yaml` → `data/processed/` |
| Source description | Authority, authors, IDs, licence, evidence type, access level | `src/describe_sources.py` → `data/sources_info.csv` |
| Chunking | 7 strategies, word-based, with provenance fields | `src/chunk.py` → `data/chunks/*.jsonl` |
| Medical taxonomy / metadata | MeSH 2-pass labelling (terms, branches, domains, subcategories, specialties, age groups, populations) + keyword clinical tags | `src/label.py`, `src/taxonomy.py`, `configs/taxonomy.yaml` |
| Embeddings | `BAAI/bge-small-en-v1.5` (Sentence-Transformers), normalized vectors | `src/embed.py` |
| FAISS index | `IndexFlatIP` (exact inner product = cosine), one per strategy | `src/embed.py` → `data/index/*.faiss` |
| Retrieval + filtering | Rank all passages → drop superseded → role filter → language filter → top 5 (`section` strategy) | `src/search.py::search` |
| LLM answer | Gemini `gemini-2.5-flash` (configurable via `GEMINI_MODEL`); system rule: answer ONLY from the numbered sources, otherwise say "don't know" | `src/demo.py::answer`, `src/config.py` |
| Citations | `[n]` markers in the answer + source label "DOC: title (vN), page X" + expandable passage text | `src/demo.py::source_label`, `build_prompt`; `src/app.py:80-83` |
| Dashboard | Streamlit, 3 tabs | `src/app.py` |
| SQLite | Optional export of CSVs + all passages | `src/database.py` |

### 4.1 Overall system architecture

```mermaid
flowchart LR
    subgraph Config["Source registry (manual input)"]
        S[configs/sources.yaml]
        P[configs/publishers.yaml<br/>licence, sensitivity, region]
        A[configs/access.yaml<br/>roles]
        T[configs/taxonomy.yaml<br/>MeSH-based]
    end

    subgraph Ext["Approved external sources"]
        NICE[NICE web + PDF]
        WHO[WHO IRIS PDF / WHO Arabic HTML]
        FDA[openFDA API JSON]
        MED[MedlinePlus Connect XML]
        WB[Web archive copy]
        ESC[ESC link only]
    end

    subgraph Pipe["Corpus pipeline (offline)"]
        ING[ingest.py<br/>versions, SHA-256, audit]
        EXT[extract.py + parsers.py]
        CLN[clean.py]
        DSC[describe_sources.py]
        CH[chunk.py<br/>7 strategies]
        EMB[embed.py<br/>bge-small-en-v1.5 + FAISS]
    end

    subgraph Store["Storage"]
        RAW[(data/raw)]
        PROC[(data/interim + processed)]
        CHK[(data/chunks *.jsonl)]
        IDX[(data/index *.faiss)]
        CSV[(data/*.csv metadata)]
        DB[(data/corpus.db<br/>optional export)]
    end

    subgraph App["Live application"]
        SRCH[search.py<br/>version + role + language filters]
        LLM[demo.py<br/>Gemini answer + citations]
        UI[Streamlit app.py<br/>Library / Ask / Results]
    end

    subgraph Eval["Evaluation (offline)"]
        LBL[label.py + taxonomy.py<br/>MeSH labels]
        EV[evaluate / version_check /<br/>metadata_check / duplicates]
        REP[(reports/*.csv)]
    end

    S --> ING
    P --> ING
    Ext --> ING --> RAW --> EXT --> PROC
    PROC --> CLN --> PROC
    RAW --> DSC --> CSV
    PROC --> CH --> CHK --> EMB --> IDX
    T --> LBL
    CHK --> LBL --> CHK
    CHK --> EV
    IDX --> EV --> REP
    CSV -.optional.-> DB
    CHK -.optional.-> DB
    CHK --> SRCH
    IDX --> SRCH
    A --> SRCH
    CSV --> SRCH
    SRCH --> LLM --> UI
    CSV --> UI
    REP --> UI
```

### 4.2 Corpus processing pipeline

```mermaid
flowchart TD
    A[configs/sources.yaml] --> B{source type}
    B -->|page_url| C[Download web page<br/>find PDF link, title, dates]
    B -->|url: API / HTML| D[Download file as is<br/>JSON / XML / HTML]
    B -->|publisher allowed = link_only| L[Keep title + link only<br/>data/links.csv]
    C --> E[SHA-256 fingerprint]
    D --> E
    E --> F{hash already in catalog?}
    F -->|yes| G[No new version]
    F -->|no| H[Save data/raw/doc/vN<br/>newest = current, older = superseded<br/>audit_log.csv]
    H --> I[extract.py: parse page by page<br/>PDF / HTML / XML / JSON / CSV / TXT]
    I --> J[clean.py: remove repeated headers/footers,<br/>NFKC, punctuation, units, bullets,<br/>abbreviations, references, language]
    J --> K[describe_sources.py:<br/>authority, licence, IDs, evidence type, access level]
    J --> M[chunk.py: fixed 200 / 300 / 200+50 overlap,<br/>section, sentence, paragraph, semantic<br/>+ tables as whole passages]
    M --> N[label.py: MeSH terms + branches]
    N --> O[taxonomy.py: domains, subcategories,<br/>specialties, age groups, populations, clinical tags<br/>labelled_chunks.csv]
    M --> P[embed.py: bge-small-en-v1.5<br/>FAISS IndexFlatIP per strategy]
    O --> Q[evaluation scripts → reports/*.csv]
    P --> Q
```

### 4.3 RAG question-to-answer pipeline (live app)

```mermaid
sequenceDiagram
    actor U as User (role, language)
    participant UI as Streamlit app.py
    participant S as search.py
    participant F as FAISS (section index)
    participant M as sources_info.csv + access.yaml
    participant G as Gemini API

    U->>UI: Question + role + language
    UI->>S: search(question, role, language)
    S->>S: embed question (bge-small-en-v1.5)
    S->>F: rank ALL passages by cosine similarity
    F-->>S: ranked passage ids
    S->>S: drop superseded versions (status != current)
    S->>M: look up access level per (doc_id, version)
    S->>S: keep only levels allowed for the role
    S->>S: keep only the selected language
    S-->>UI: top 5 passages
    UI->>G: system rules + numbered sources [1]..[5] + question
    G-->>UI: short answer with [n] citations
    UI-->>U: answer + expandable sources (guideline, version, pages)<br/>+ "See also" link-only sources on the same topic
```

---

## 5. Dataset and corpus statistics (snapshot A unless marked)

| Statistic | Value | Source |
|---|---|---|
| Configured sources | 9 (8 downloaded + 1 link-only) | `configs/sources.yaml` |
| Distinct publications stored as text | 7 (+ 1 archived old copy of NG136) | `configs/sources.yaml`, `data/documents.csv` |
| Link-only sources | 1 (ESC 2024 hypertension) | `data/links.csv` |
| Document versions | 11 | `data/documents.csv` (committed) |
| Current / superseded | 7 current / 4 superseded | `data/documents.csv` |
| Publishers | 5 (nice.org.uk, who.int, api.fda.gov, connect.medlineplus.gov, escardio.org) | `configs/publishers.yaml` |
| Regions | UK, worldwide, US, Europe | `data/sources_info.csv` |
| Formats supported | 6: PDF, HTML, XML, JSON, CSV, TXT | `src/extract.py::READERS` |
| Formats actually used | 4: PDF (5 docs), HTML (1), JSON (1), XML (1) | `data/documents.csv` (`file` column), `data/sources_info.csv` (`access_method`) |
| Languages | 2: English (all but one), Arabic (WHO fact sheet) | `reports/quality_report.csv` |
| Pages processed | 580 over all 11 versions; 304 in current versions | `reports/quality_report.csv` (`pages`) |
| Tables extracted | 27 over all versions (WHO 18; NG136 3 per version) | `reports/quality_report.csv` |
| References extracted | 106 (all WHO 2021) | `data/references.csv` |
| Abbreviations learned | 89 | `data/abbreviations.csv` |
| Passages per strategy (all versions) | fixed_200 885 · fixed_300 601 · fixed_200_overlap_50 1,165 · section 1,437 · sentence 973 · paragraph 1,060 · semantic 1,144 (total 7,265) | `reports/retrieval_results.csv` (`chunks`) |
| Paragraphs checked for splitting (current docs) | 3,153 | `reports/split_safety.csv` |
| Labelled passages | 824 (current `section` passages; 818 English, 6 Arabic) | `data/labelled_chunks.csv` |
| Passages with ≥1 MeSH term | 772 / 824 (mean 7.6 terms per passage, max 45) | `data/labelled_chunks.csv` |
| Passages with ≥1 clinical tag | 361 / 824 (recommendation 232, dosage 86, evidence summary 85, contraindication 55, warning 22, indication 8) | `data/labelled_chunks.csv` |
| Taxonomy categories | 5 domains + 1 fallback; 7 subcategories; 7 specialties; 5 age groups; 6 clinical tags; 4 evidence types | `configs/taxonomy.yaml` |
| Domain labels (excluding the fallback) | prevention 70, medication safety 38, public health 26, pediatrics 15, dentistry 15; "general medicine" fallback 685 | `data/labelled_chunks.csv` |
| Benchmark | 50 questions, 56 answer locations (44 questions with 1 location, 6 with 2) | `data/eval/questions.csv` |
| Benchmark coverage | NICE NG136 19 · NICE NG28 13 · NICE NG238 12 · WHO 2021 12 (no questions on FDA, MedlinePlus, Arabic) | `data/eval/questions.csv` |
| Near-duplicate pairs (current `section` passages, 5-word shingle Jaccard ≥ 0.5) | 114 (110 within one document, 4 across documents; 31 with similarity ≥ 0.9; 20 identical) | `reports/duplicates.csv` |
| Access roles / levels | 3 roles (public, clinician, admin); 4 levels (public, restricted, ask_first, link_only) | `configs/access.yaml` |
| Automated tests | 91 | `tests/` (section 7) |

**Snapshot B (local demo corpus, 2026-12-01; not used for official results):** 8 text versions available locally (7 current + archived NG136 2019); 343 pages; passages per strategy: fixed_200 613, fixed_300 418, fixed_200_overlap_50 807, section 891, sentence 674, paragraph 749, semantic 794 (from the `chunk.py` console output and the `data/chunks/*.jsonl` line counts).

---

## 6. Evaluation methodology and results (snapshot A)

### 6.1 Method shared by all experiments
- **Benchmark:** 50 questions written from the guidelines, each with an expected document, page(s), short answer, and an *evidence sentence* picked automatically (`src/find_evidence.py`: the sentence with the most answer words, ties broken by embedding similarity).
- **Relevance rule:** a retrieved passage counts as correct if it comes from the expected document **and contains ≥ 80% of the evidence sentence's words** (`src/evaluate.py::matching_answer`, `MIN_OVERLAP = 0.8`). Repeats of the same answer location count once.
- **Retrieval:** question embedded with bge-small-en-v1.5; FAISS ranks all passages; superseded versions removed; top K = 5.
- **Metrics:** Hit@5 (any correct in top 5), P@5, R@5 (share of answer locations found), MRR, nDCG@5 (binary gains), each averaged over the 50 questions.
- **Only averages are saved.** No per-question result file exists, so confidence intervals or significance tests **were not computed**.

### 6.2 Chunking evaluation (`reports/retrieval_results.csv`)

| Strategy | Chunks | Hit@5 | P@5 | R@5 | MRR | nDCG@5 | Paragraphs split (`split_safety.csv`) |
|---|---|---|---|---|---|---|---|
| fixed_200 | 885 | 0.84 | 0.168 | 0.79 | 0.637 | 0.665 | 12.7% |
| fixed_200_overlap_50 | 1,165 | 0.84 | 0.168 | 0.80 | 0.635 | 0.663 | 4.1% |
| fixed_300 | 601 | **0.86** | **0.172** | **0.81** | 0.633 | 0.658 | 8.7% |
| paragraph | 1,060 | 0.72 | 0.144 | 0.68 | 0.598 | 0.598 | **1.5%** |
| section | 1,437 | 0.80 | 0.160 | 0.76 | **0.682** | **0.684** | 3.7% |
| semantic | 1,144 | 0.72 | 0.144 | 0.67 | 0.575 | 0.582 | 10.9% |
| sentence | 973 | 0.74 | 0.148 | 0.69 | 0.541 | 0.562 | 9.6% |

**Findings:**
- **fixed_300 finds the answer most often** (Hit@5 0.86), but **section ranks it highest** (best MRR 0.682 and nDCG@5 0.684) and splits far fewer paragraphs (3.7% vs 8.7%). That's why the app uses `section` (`src/search.py:11-12`, comment: "ranks the right answer first most often").
- Larger fixed windows help recall partly because a bigger passage is more likely to contain 80% of the evidence sentence. The matching rule favours long passages, so keep that in mind when interpreting.
- Paragraph chunking is the safest for clinical context (1.5% split) but retrieves worse (Hit@5 0.72). Context safety and retrieval trade off against each other.
- Semantic chunking didn't beat simple methods here (Hit@5 0.72, MRR 0.575) and splits 10.9% of paragraphs.
- P@5 is low for all strategies (≤ 0.172) because most questions have one answer location, so at most 1 of 5 results can be relevant (maximum ≈ 0.2).
- With 50 questions, differences of 0.02–0.04 (1–2 questions) are **not shown to be significant**.

### 6.3 Version-safety evaluation (`reports/version_results.csv`)

**Setup:** an outdated NICE NG136 copy (web archive, Dec 2020; `nice_ng136_2019`) is deliberately added to the library alongside superseded versions. The same 50 questions are run with the version filter **off** (all versions ranked) and **on** (only `status == current`).

| Strategy | Outdated share of top-5 results (off) | Questions with ≥1 outdated result (off) | Same, filter on | Hit@5 off → on | MRR off → on |
|---|---|---|---|---|---|
| fixed_200 | 37.6% | 78% | 0% | 0.78 → 0.84 | 0.639 → 0.637 |
| fixed_200_overlap_50 | 40.4% | 82% | 0% | 0.76 → 0.84 | 0.579 → 0.635 |
| fixed_300 | 41.6% | 86% | 0% | 0.80 → 0.86 | 0.575 → 0.633 |
| paragraph | 37.6% | 76% | 0% | 0.72 → 0.72 | 0.590 → 0.598 |
| section | 39.2% | 76% | 0% | 0.74 → 0.80 | 0.632 → 0.682 |
| semantic | 38.0% | 82% | 0% | 0.68 → 0.72 | 0.510 → 0.575 |
| sentence | 39.6% | 80% | 0% | 0.66 → 0.74 | 0.477 → 0.541 |

**Findings:**
- Without version control, **76–86% of questions got at least one outdated passage**, and **38–42% of all top-5 results were outdated**.
- With the filter on, outdated results drop to **0%** for every strategy, and Hit@5 **rises or stays equal** (+0.00 to +0.08). Removing old copies frees slots for current evidence.
- The filter works by status, which comes from content fingerprints. It's tested in `tests/test_versions.py::test_search_never_returns_superseded`.
- **Historical MVP comparison:** no MVP version-safety results are stored, so none can be shown.

### 6.4 Metadata retrieval evaluation (`reports/metadata_results.csv`)

**Setup:** questions are labelled with MeSH terms using the same code as the passages; 47 of 50 questions get ≥1 term (49 for `section`). **MeSH filter** keeps only passages that share a term with the question. **MeSH boost** combines vector rank and term-overlap rank with reciprocal rank fusion (k = 60). The version filter is on.

| Strategy | Hit@5 vector only | Hit@5 MeSH filter | Hit@5 MeSH boost | MRR vector / filter / boost |
|---|---|---|---|---|
| fixed_200 | 0.86 | 0.82 | 0.86 | 0.659 / 0.619 / 0.637 |
| fixed_200_overlap_50 | 0.84 | 0.80 | 0.86 | 0.637 / 0.617 / 0.650 |
| fixed_300 | 0.86 | 0.80 | 0.82 | 0.647 / 0.612 / 0.661 |
| paragraph | 0.74 | 0.70 | 0.76 | 0.588 / 0.543 / 0.575 |
| section | 0.80 | **0.64** | 0.72 | 0.682 / 0.546 / 0.575 |
| semantic | 0.72 | 0.68 | 0.74 | 0.562 / 0.537 / 0.567 |
| sentence | 0.74 | 0.70 | 0.72 | 0.534 / 0.507 / 0.527 |

**Findings:**
- **MeSH filtering lowered Hit@5 for every strategy** (−0.04 to −0.16; worst for `section`, 0.80 → 0.64). A hard filter throws away correct passages whose wording doesn't map to the same MeSH term.
- **MeSH boosting is mixed:** small gains for 3 strategies (+0.02), losses for 3, and a tie for fixed_200. There's no consistent benefit, so the app uses **vector search only**.
- As explained in section 0, the "vector only" row comes from a slightly different chunk state than table 6.2. Compare only within this table.

### 6.5 Data-quality evaluation

| Aspect | Result | Source |
|---|---|---|
| Cleaning effectiveness | NICE PDFs: 13.0–18.4% of characters removed as boilerplate; 0–2 boilerplate pages per document; 0–686 lines removed | `reports/quality_report.csv` |
| Cleaning side effect | WHO −2.8%, web/API docs −0.7 to −0.0% (text *grew* because abbreviations were expanded) | `reports/quality_report.csv` |
| Missing metadata | `published` missing for FDA label and MedlinePlus (API answers have no page dates) | `reports/quality_report.csv` (`missing_metadata`) |
| Duplicates | 114 near-duplicate pairs, mostly repetition inside a guideline (NG28: 73 pairs); 4 across documents; 20 identical pairs | `reports/duplicates.csv` |
| Metadata completeness | Empty in labelled passages: age_groups 604/824, populations 578, clinical_tags 463, specialties 287, subcategories 101, mesh_terms 52; domains fall back to "general medicine" for 685 | `data/labelled_chunks.csv` |
| Clinical context preservation | Paragraphs split: 1.5% (paragraph) to 12.7% (fixed_200); section 3.7% | `reports/split_safety.csv` |
| Identified issues | 37 labelled passages under 20 words; 28 with exactly repeated text; WHO copyright/contents pages kept as passages; 76 distinct `section_type` values with near-duplicates ("Recommendations" vs "3 Recommendations") | `data/labelled_chunks.csv` (profiled 2026-12-01) |

**Not done (don't present as completed):** no formal EDA notebook, no statistical tests, no expert review of labels, no evaluation of the Gemini answers (faithfulness, citation correctness), no latency measurements.

---

## 7. Automated testing

**Latest verified run: 2026-12-01, local working copy (Gemini version), `pytest`:** **91 tests: 89 passed, 2 failed.**
- The 2 failures (`tests/test_metadata.py::test_chunk_fields`, `test_required_fields_are_filled`) check the **real chunk files on disk** for MeSH label fields. On the presentation laptop, `label.py` / `taxonomy.py` haven't been run on snapshot B yet, so the fields are missing. These failures come from the environment state, not from a code defect. They should pass after running `src/label.py` and `src/taxonomy.py`.
- To run: `.\.venv\Scripts\python.exe -m pytest`.

| Test file | Tests | Covers |
|---|---|---|
| test_ingest.py | 19 | Versioning, hash recovery, corrupt/truncated PDFs, history preservation, failure reporting |
| test_demo.py | 14 | LLM request grounding (system rules, numbered sources), refusal/empty/truncated answers, API errors don't leak details, network errors, key loading |
| test_taxonomy.py | 9 | MeSH tree logic, domains, age groups vs populations, clinical tags, cross-references ignored |
| test_config.py | 8 | API key from env or `.env`, precedence, missing key, model override |
| test_metadata.py | 7 | Metadata dictionary matches real files; required fields filled |
| test_sources.py | 7 | Evidence type, language, authors, identifiers |
| test_versions.py | 5 | Newest = current; search never returns superseded |
| test_parsers.py | 4 | Common shape for all 6 formats, PDF tables, contents pages |
| test_clean.py | 4 | Bullets, list items, references |
| test_access.py | 3 | Licence-first access level, role visibility, public never sees restricted |
| test_audit.py | 3 | Audit events for new versions/status changes |
| test_metadata_check.py | 3 | MeSH filter and boost logic |
| test_chunk.py | 2 | Long sections cut between paragraphs; tables are one passage |
| test_database.py | 1 | Lists flattened for SQLite |
| test_links.py | 1 | Link-only keeps title + link, no text |
| test_search.py | 1 | Language filter |

**Important functions without tests:** the evaluation metrics (`evaluate.py::score`, `mark`) and `version_check.py`; semantic/sentence/fixed chunking; `duplicates.py`; header/footer removal and abbreviation expansion (`clean.py`); embedding/FAISS; the Streamlit UI; no end-to-end test with a live Gemini call (a single manual live call succeeded, see section 9).

---

## 8. SQL and database status

- **SQL appears in one file only:** `src/database.py`. It copies `documents`, `sources_info`, `links`, `audit_log`, `references` (from CSV) and **all passages of all 7 strategies** (from `data/chunks/*.jsonl`, plus a `strategy` column) into `data/corpus.db` with `pandas.to_sql(if_exists="replace")`. List fields are joined with `"; "`.
- **One query** is run as an example: number of current `section` passages tagged *contraindication* per document, joined with `sources_info` for evidence type and region (`src/database.py:43-51`).
- **Schema** (simulated from committed data on 2026-12-01): `documents` (11 rows), `sources_info` (12), `links` (1), `audit_log` (1), `references` (106), `passages` (≈7,265 = sum of chunk counts). **No primary keys or foreign keys** are declared. The logical key is `(doc_id, version)` for document-level tables and `(strategy, chunk_id)` for passages.
- **SQLite is an optional export.** `data/corpus.db` doesn't exist in the repo (gitignored) and hasn't been built on the presentation laptop.
- **The dashboard reads CSV files directly** (`pd.read_csv` in `src/app.py`). **Retrieval** reads JSONL + FAISS. **Version, access and language filtering are Python list filters** (`src/search.py:44-51`), not SQL.
- **Possible future work (not done):** primary/foreign keys; a normalized `passage_tags` table instead of `"; "` strings; views (e.g. `current_passages`); window functions for "latest version per document"; per-question evaluation results stored as a table for EDA.

---

## 9. Dashboard and live demonstration

### 9.1 Tabs (`src/app.py`)
- **Library:**
  - Document table (title, publisher, version, status, dates, link).
  - Source information and access table (`sources_info.csv`).
  - Link-only sources (`links.csv`).
  - Data-quality report.
  - Near-duplicate count and table.
- **Ask:**
  - Pick one of the 50 benchmark questions or type your own.
  - Choose a role (public / clinician / admin) and a language (all / en / ar).
  - Shows a box with the **expected evidence sentence** for benchmark questions.
  - Shows the Gemini answer with `[n]` citations.
  - Shows 5 expandable sources (guideline, version, pages, full passage text).
  - Shows a caption with the strategy and filters, and **"See also"** links to link-only sources on the same topic (e.g. ESC 2024 for hypertension).
- **Results:**
  - Chunking table + bar chart with a metric selector (Hit@5, R@5, MRR, nDCG@5, P@5).
  - Version-safety table + chart of questions with outdated results (filter off).
  - Metadata filter table + Hit@5 chart for the `section` strategy.

### 9.2 Launch
```powershell
cd c:\Users\momen\.vscode\e-health-main
.\.venv\Scripts\python.exe -m streamlit run src/app.py
# opens http://localhost:8501
```
Search only, no LLM (backup):
```powershell
.\.venv\Scripts\python.exe src\search.py How should a diagnosis of hypertension be confirmed?
```
**Environment variables** (in `.env` next to `README.md`, never shown on screen):
- `GEMINI_API_KEY`: required for answers.
- `GEMINI_MODEL`: optional, default `gemini-2.5-flash`.

**LLM provider actually configured:** Google Gemini, `gemini-2.5-flash`. A live end-to-end call was verified on 2026-12-01: the question "What HbA1c level should adults with type 2 diabetes aim for?" returned 48 mmol/mol (6.5%) / 53 mmol/mol (7.0%) with citations to NICE NG28 v2, page 13.

### 9.3 Demo questions (checked on 2026-12-01 against the live index, clinician role: 40/50 benchmark questions have the correct evidence in the top 5)

| Question (benchmark id) | Expected evidence | Live check |
|---|---|---|
| "What HbA1c level should adults with type 2 diabetes aim for?" (q07) | NICE NG28 – 48 mmol/mol (6.5%), or 53 mmol/mol (7.0%) on drugs causing hypoglycaemia | Rank 1, NG28 v2 p.13; Gemini answer verified |
| "When should atorvastatin 20 mg be offered for primary prevention?" (q12) | NICE NG238 – people with 10-year QRISK3 ≥ 10% | Rank 1, NG238 v2 p.23 |
| "What should be done if blood pressure readings are different between the two arms?" (q02) | NICE NG136 – difference > 15 mmHg → repeat measurements | Rank 1, NG136 v4 p.8 |
| Backup: "At what blood pressure should medicine for hypertension be started?" (q16) | Two expected locations: WHO 2021 – SBP ≥ 140 or DBP ≥ 90 mmHg; NICE NG136 – stage 2 (≥ 160/100) offer medicine, stage 1 under 80 with extra risk discuss medicine. Good for showing two guidelines side by side | Rank 1, WHO v1 p.19 |

Avoid during the demo (correct evidence **not** in top 5 on the live index): q03, q04, q05, q11, q17, q33, q36, q44, q45, q47.

### 9.4 2–3 minute demo sequence
1. **Library (30 s):** show current vs superseded versions (incl. the deliberately added 2019/2020 NG136 copy), the source information table (licence, access level) and the ESC link-only row.
2. **Ask (60–75 s):** select q07 → role *clinician* → **Ask**. Point out the expected-evidence box, the `[n]` citations and one opened source (NG28 v2, page 13). Then type q12 or q02.
3. **Ask, safety (15 s):** point at the caption "Superseded versions are filtered out", then mention the 76–86% → 0% result.
4. **Results (30 s):** chunking chart (switch metric Hit@5 → MRR to show the fixed_300 vs section trade-off), then the version-safety chart.

### 9.5 Possible failures and backups
| Risk | Symptom | Backup |
|---|---|---|
| No internet / Gemini outage / rate limit (429) | Red error in Ask | Sources are still listed below the error; read them, or run `src\search.py` |
| Key missing | "GEMINI_API_KEY is missing or empty" | Check that `.env` is saved |
| Model retired | "configured Gemini model is unavailable" | Set `GEMINI_MODEL` to another current Gemini model |
| First query slow | 10–30 s while the embedding model loads | Ask one warm-up question before presenting |
| **Mixed snapshot in Library/Results** | Library shows 16 versions (8 with missing files) and newer quality numbers; Results show snapshot-A numbers | Say "results are from the evaluated snapshot; the library was refreshed today", or regenerate everything before the talk (see below) |
| Arabic | English question with language = ar gives weak matches (English-only embedding model) | Don't demo Arabic retrieval quality; show only the language filter |
| Screenshots | Not captured by this tool | Take them manually from the running app as a fallback slide |

**To make the dashboard consistent before presenting (optional, ~20–40 min, needs internet for the ~300 MB MeSH download):** run `label.py`, `taxonomy.py`, `evaluate.py`, `version_check.py`, `metadata_check.py`, `duplicates.py` on snapshot B. This produces new numbers (snapshot B), which would then replace the tables above. Don't mix the two.

---

## 10. Achievements and limitations

**Technical achievements:** end-to-end, version-aware, licence-aware evidence pipeline over 6 parsers and 4 live source types; 7 chunking corpora; MeSH taxonomy and 824-passage labelled set; role/language/version filters applied before generation; grounded answers with page-level citations; 91 automated tests.

**Research findings:**
1. Version control is essential: 76–86% of questions retrieved outdated text without it, 0% with it, and accuracy didn't drop.
2. Section-aware chunking ranks evidence best (MRR 0.682) while splitting only 3.7% of paragraphs; fixed_300 finds the most answers (Hit@5 0.86).
3. Semantic chunking didn't outperform simple methods on this corpus.
4. A hard MeSH filter hurts retrieval (−0.04 to −0.16 Hit@5); boosting gives no consistent gain.

**Since the midterm (inferred from data dates, verify):** API/XML/HTML sources, Arabic, link-only licensing, access control, taxonomy and labels, audit log, metadata dictionary with tests, MeSH experiments, dashboard, LLM switched to Gemini (local).

**Remaining technical limitations:**
- Small benchmark (50 questions, 4 documents) with automatic evidence sentences; only averaged metrics, no significance testing.
- English-only embedding model; Arabic not evaluated.
- Taxonomy labels are automatic and sparse; no expert validation.
- All sources are public, so restricted access is only shown in tests; no user authentication.
- Raw historical files aren't portable (not in git).
- SQLite export is unused by the app and has no keys.
- LLM answers aren't evaluated (faithfulness and citation accuracy unmeasured).
- Evaluation reports and the local library are from different snapshots (section 0).

**Clinical validation limitations:** no clinician reviewed answers or labels; guidelines are mostly UK (NICE) and may not match Canadian practice; the system isn't a medical device and mustn't be used for patient care.

**Realistic future work:**
- Save per-question results and add statistical tests.
- Expert-reviewed benchmark and labels.
- Multilingual embeddings (e.g. for Arabic/French).
- Measure answer faithfulness and citation correctness.
- Proper database keys/views and EDA notebooks.
- More sources (Canadian guidelines, e.g. Hypertension Canada, Diabetes Canada).
- Real restricted documents and authentication.

**Potential e-Hospital integration (proposal, not implemented):** expose `search()` + `answer()` as a service; map e-Hospital staff roles to `configs/access.yaml`; ingest hospital protocols as `sensitivity: restricted`; use the version/audit system for protocol updates; keep patient data out unless privacy requirements are met. Open questions for Dr. Abbas: which documents and formats, which roles, languages, update/approval process, PHI policy, integration interface, and whether staff can provide evaluation questions.

---

## 11. References

**Medical sources (from `configs/sources.yaml`):**
1. NICE. *Hypertension in adults: diagnosis and management* (NG136), 2019, updated 2026. https://www.nice.org.uk/guidance/ng136 (archived 2020 copy: https://web.archive.org/web/20201223184347/http://www.nice.org.uk/guidance/ng136)
2. NICE. *Type 2 diabetes in adults: management* (NG28), 2015, updated 2026. https://www.nice.org.uk/guidance/ng28
3. NICE. *Cardiovascular disease: risk assessment and reduction, including lipid modification* (NG238), 2023. https://www.nice.org.uk/guidance/ng238
4. World Health Organization. *Guideline for the pharmacological treatment of hypertension in adults*. Geneva: WHO; 2021. ISBN 978-92-4-003398-6. https://www.who.int/publications/i/item/9789240033986
5. World Health Organization. Hypertension fact sheet (Arabic). https://www.who.int/ar/news-room/fact-sheets/detail/hypertension
6. U.S. FDA. openFDA Drug Label API – metformin. https://open.fda.gov/apis/drug/label/
7. U.S. National Library of Medicine. MedlinePlus Connect (hypertension, ICD-10 I10). https://medlineplus.gov/connect/overview.html
8. Mc Namara K, et al. *2024 ESC Guidelines for the management of elevated blood pressure and hypertension*. European Heart Journal, 2024 (link only). https://www.escardio.org/guidelines/

**Taxonomy and methods:**

9. U.S. National Library of Medicine. Medical Subject Headings (MeSH), XML descriptor file. https://www.nlm.nih.gov/mesh/
10. Xiao S, Liu Z, Zhang P, Muennighoff N. *C-Pack: Packaged Resources To Advance General Chinese Embedding* (BGE models), arXiv:2309.07597, 2023. Model: https://huggingface.co/BAAI/bge-small-en-v1.5
11. Reimers N, Gurevych I. *Sentence-BERT*. EMNLP 2019.
12. Johnson J, Douze M, Jégou H. *Billion-scale similarity search with GPUs*. IEEE Transactions on Big Data, 2019 (FAISS); Douze M, et al. *The Faiss library*, arXiv:2401.08281, 2024.
13. Lewis P, et al. *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. NeurIPS 2020.
14. Järvelin K, Kekäläinen J. *Cumulated gain-based evaluation of IR techniques*. ACM TOIS, 2002 (nDCG).
15. Cormack GV, Clarke CLA, Büttcher S. *Reciprocal rank fusion outperforms Condorcet and individual rank learning methods*. SIGIR 2009 (used for MeSH boost).
16. Broder AZ. *On the resemblance and containment of documents*. 1997 (shingling/Jaccard, used for duplicates).

**Software:**

17. Streamlit. https://streamlit.io
18. Google Gemini API, `google-genai` Python SDK. https://ai.google.dev/
19. PyMuPDF. https://pymupdf.readthedocs.io
20. NLTK (Punkt sentence tokenizer, stop words). Bird S, Klein E, Loper E. *Natural Language Processing with Python*. O'Reilly, 2009.
21. langdetect (Python port of Shuyo N., *language-detection*, 2010). https://pypi.org/project/langdetect/
22. Barbaresi A. *htmldate: A Python package to extract publication dates from web pages*. JOSS, 2020.
23. Beautiful Soup, pandas, PyYAML, requests, SQLite, pytest.

Check citation details (author lists, years) against the original publications before putting them on a slide.

---

## 12. Accuracy checklist for the slides
- [ ] All results tables are labelled "snapshot A (committed, documents downloaded 2026-10-25 to 2026-11-17)".
- [ ] No MVP numbers in the same table as final numbers.
- [ ] The metadata experiment is presented separately from the chunking table.
- [ ] Say "addressed with evidence" for the professor's list: 20 ✅, 4 partial, final report not in repo.
- [ ] Gemini is the provider in the demo, matching GitHub `main`.
- [ ] e-Hospital is presented as future work only.
- [ ] Not claimed: clinical validation, answer-quality evaluation, statistical significance, EDA, SQL use in the app.

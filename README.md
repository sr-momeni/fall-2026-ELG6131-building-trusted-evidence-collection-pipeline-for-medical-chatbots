# Trusted Evidence Collection for Medical Chatbots

ELG 6131 - e-Health, Fall 2026 - Group 6 (Salar Momeni, Farnaz Shokri)

Project #6. Pipeline that collects approved medical guidelines (hypertension,
type 2 diabetes, lipids), keeps track of their versions, cleans them, splits
them into passages with source/version/page info, and compares how different
preparation choices affect retrieval quality (Hit@5, P@5, R@5, MRR, nDCG@5).
It also measures how often outdated guideline text reaches the results with
and without version control, and flags near-duplicate passages.

This is a research prototype, not a clinical decision tool.

## Quick start

The shortest way from a fresh clone to the running app (Windows, Python 3.11).
The steps are explained in the sections below.

```
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install requests beautifulsoup4 pymupdf pandas pyyaml sentence-transformers faiss-cpu pytest htmldate google-genai python-dotenv streamlit langdetect nltk
.\.venv\Scripts\python.exe -c "import nltk; nltk.download('punkt_tab'); nltk.download('stopwords')"

# start a new document catalog (see "Running on a fresh clone")
move data\documents.csv data\documents.old.csv
move data\audit_log.csv data\audit_log.old.csv

.\.venv\Scripts\python.exe src\ingest.py
.\.venv\Scripts\python.exe src\extract.py
.\.venv\Scripts\python.exe src\clean.py
.\.venv\Scripts\python.exe src\describe_sources.py
.\.venv\Scripts\python.exe src\chunk.py
.\.venv\Scripts\python.exe src\embed.py
```

Then create a file named `.env` next to this README with the line
`GEMINI_API_KEY=your-key` and start the dashboard:

```
.\.venv\Scripts\python.exe -m streamlit run src/app.py
```

It opens at http://localhost:8501. Searching works without a key; only the
written answer needs Gemini. The full pipeline, including the evaluation
scripts, is under [Pipeline](#pipeline).

## Sources

| id | source | format | stored |
|---|---|---|---|
| `nice_ng136` | NICE NG136, hypertension in adults | web page + PDF | text |
| `nice_ng28` | NICE NG28, type 2 diabetes in adults | web page + PDF | text |
| `nice_ng238` | NICE NG238, cardiovascular risk and lipids | web page + PDF | text |
| `who_htn_2021` | WHO guideline, pharmacological treatment of hypertension | web page + PDF | text |
| `who_htn_factsheet_ar` | WHO hypertension fact sheet (Arabic) | web page | text |
| `fda_metformin_label` | US FDA drug label for metformin | API (JSON) | text |
| `medlineplus_hypertension` | MedlinePlus summary, high blood pressure | API (XML) | text |
| `nice_ng136_2019` | older copy of NG136 (web archive), for the version test | web page + PDF | text, superseded |
| `esc_htn_2024` | ESC 2024 hypertension guideline (copyright) | - | link only |

The list lives in `configs/sources.yaml`; licence, region and update rules per
publisher are in `configs/publishers.yaml`. Rules for adding a source are in
`docs/source_criteria.md`.

## Setup

With conda:

```
conda env create -f environment.yml
conda activate ehealth
```

Or with a virtual environment (Windows):

```
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install requests beautifulsoup4 pymupdf pandas pyyaml sentence-transformers faiss-cpu pytest htmldate google-genai python-dotenv streamlit langdetect nltk
```

The chunking and labelling steps also need two small NLTK data files:

```
python -c "import nltk; nltk.download('punkt_tab'); nltk.download('stopwords')"
```

## Folders

```
configs/          approved sources, publishers, roles, taxonomy (the only manual input)
data/raw/         original pages, PDFs, API answers, never edited (not in git)
data/interim/     text per page from each file (not in git)
data/processed/   cleaned text (not in git)
data/chunks/      passages for each chunking method (not in git)
data/index/       FAISS search index for each method (not in git)
data/corpus.db    SQLite copy of documents + passages (optional, not in git)
data/eval/        test questions + where the answers are
docs/             source criteria and metadata dictionary
src/              pipeline code
tests/            automatic checks (ingest, versions, parsers, cleaning, taxonomy, access, metadata, answers)
reports/          quality report and experiment results
```

## Pipeline

Run in this order from the project root:

```
python src\ingest.py            # download approved documents, versions    -> data/raw/
python src\extract.py           # PDF/HTML/XML/JSON to text, page by page   -> data/interim/
python src\clean.py             # remove headers/footers/junk, normalize    -> data/processed/
python src\describe_sources.py  # authority, licence, language, access      -> data/sources_info.csv
python src\chunk.py             # split into passages, 7 methods            -> data/chunks/
python src\label.py             # MeSH terms for every passage              -> data/chunks/
python src\taxonomy.py          # domains, specialties, clinical tags       -> data/labelled_chunks.csv
python src\embed.py             # passages to vectors + index               -> data/index/
python src\evaluate.py          # score each chunking method                -> reports/
python src\version_check.py     # outdated results with/without filter      -> reports/
python src\metadata_check.py    # vector search vs MeSH filter/boost        -> reports/
python src\duplicates.py        # find near-duplicate passages              -> reports/
python src\database.py          # documents + passages into SQLite          -> data/corpus.db
```

`label.py`, `taxonomy.py` and `metadata_check.py` download the MeSH file from
the US National Library of Medicine the first time (about 300 MB unzipped,
saved compressed in `data/raw/mesh/`).

Chunking methods: `fixed_200`, `fixed_300`, `fixed_200_overlap_50`, `section`,
`sentence`, `paragraph`, `semantic` (sizes in words). Tables are always kept
as one passage. The app searches the `section` passages.

## Running on a fresh clone

The downloaded files (`data/raw/`) are not in git, but `data/documents.csv`
is. It lists every version we have downloaded, including older ones that the
publishers no longer serve. On a new computer:

- `ingest.py` downloads today's version of each source, but it cannot restore
  the older versions. It reports "recovery incomplete" for each one, keeps
  their catalog rows and exits with code 1.
- `extract.py` then stops with `FileNotFoundError` on the first file that is
  not on disk.

To start a new catalog, move `data/documents.csv` and `data/audit_log.csv`
aside before running `ingest.py` (as in the Quick start). The catalog is
then built from your own downloads. The older NICE NG136 copy is still
included, because `configs/sources.yaml` downloads it from the web archive as
its own source, so the version test keeps working.

Guidelines are updated over time, so a new download can produce different
passages and slightly different scores from the ones saved in `reports/`.

## Troubleshooting

| Problem | What to do |
|---|---|
| `LookupError: Resource punkt_tab not found` | Run the NLTK download command from [Setup](#setup). |
| `extract.py` stops with `FileNotFoundError` | See [Running on a fresh clone](#running-on-a-fresh-clone). |
| `label.py` is slow the first time | It downloads the MeSH file once (about 300 MB unzipped). |
| The first question in the app takes 10-30 s | The embedding model is loading; later questions are fast. |
| "GEMINI_API_KEY is missing or empty" | Save `.env` next to this README (not inside `.venv`) and click Ask again. |
| Gemini error 429 | The API rate limit was reached; wait a minute and ask again. The retrieved sources are still shown. |
| Two tests in `tests/test_metadata.py` fail | They check the real chunk files, so run `label.py` and `taxonomy.py` first. |
| `pytest` cannot write to the temp folder | Run `pytest --basetemp=.pytest_tmp`. |

## Outputs

- `data/documents.csv` - every document version: title, dates, fingerprint, current/superseded
- `data/sources_info.csv` - authority, licence, language, evidence type, region, access level per version
- `data/links.csv` - link-only sources (title and link, never the text)
- `data/labelled_chunks.csv` - labelled reference dataset (current `section` passages)
- `data/references.csv` - reference lists found in the documents
- `data/audit_log.csv` - new versions and status changes over time
- `data/eval/questions.csv` - 50 test questions, one row per place the answer is
- `reports/quality_report.csv` - what cleaning removed from each document
- `reports/split_safety.csv` - share of paragraphs each chunking method cuts apart
- `reports/retrieval_results.csv` - Hit@5, P@5, R@5, MRR, nDCG@5 for each chunking method
- `reports/version_results.csv` - share of outdated results, version filter off vs on
- `reports/metadata_results.csv` - Hit@5 and MRR for vector search, MeSH filter and MeSH boost
- `reports/duplicates.csv` - near-duplicate passage pairs (5-word phrase overlap >= 50%)

Every field is explained in `docs/metadata_dictionary.md`.

To test version control, `configs/sources.yaml` also lists an older copy of
NICE NG136 (2019, from the web archive). It is marked superseded automatically.

## Main results

These come from the files in `reports/`: 50 test questions, top 5
results, with old versions filtered out unless stated otherwise.

| Chunking method | Hit@5 | MRR | Questions with outdated text, filter off | Same, filter on |
|---|---|---|---|---|
| `fixed_200` | 0.84 | 0.637 | 78% | 0% |
| `fixed_200_overlap_50` | 0.84 | 0.635 | 82% | 0% |
| `fixed_300` | 0.86 | 0.633 | 86% | 0% |
| `paragraph` | 0.72 | 0.598 | 76% | 0% |
| `section` | 0.80 | 0.682 | 76% | 0% |
| `semantic` | 0.72 | 0.575 | 82% | 0% |
| `sentence` | 0.74 | 0.541 | 80% | 0% |

- `fixed_300` finds the answer most often, but `section` ranks it highest
  (best MRR) and cuts fewer paragraphs apart, so the app uses `section`.
- Without the version filter, 76-86% of questions get at least one passage
  from an outdated guideline. With it, none do, and Hit@5 stays the same or
  goes up.
- Keeping only passages that share a MeSH term with the question lowered
  Hit@5 for every method (`reports/metadata_results.csv`), so the app uses
  plain vector search.

## Search and tests

Search only (no LLM), old versions are filtered out:

```
python src\search.py How should a diagnosis of hypertension be confirmed?
```

Tests:

```
pytest
```

`tests/test_metadata.py` also checks the real files in `data/chunks/`, so run
the whole pipeline (including `label.py` and `taxonomy.py`) before it.

## Demo

1. Put your Google Gemini API key in a `.env` file in the project root:
   `GEMINI_API_KEY=your-key`
2. Ask one question in the terminal:
   ```
   python src\demo.py What HbA1c target should most adults with type 2 diabetes aim for?
   ```
3. Or run the dashboard:
   ```
   streamlit run src/app.py
   ```

The dashboard has three tabs:

- **Library**: all guidelines with version, dates and status, source information
  and access level, link-only sources, data quality, near-duplicates
- **Ask**: pick a test question or write your own, choose a role (public,
  clinician, admin) and a language; the answer is written only from our
  guidelines, with sources (guideline, version, page)
- **Results**: chunking method scores, version safety and MeSH filter results

Answers are written by Google Gemini through the official `google-genai` SDK. The default model is `gemini-2.5-flash`; set `GEMINI_MODEL` in the process environment or root `.env` to use another one. Retrieval and evaluation remain local; only the question and the 5 retrieved passages are sent to Gemini.

On Windows, launch with `.\.venv\Scripts\python.exe -m streamlit run src/app.py`. Store `.env` beside this README, not inside `.venv`. A nonempty process `GEMINI_API_KEY` takes precedence; otherwise each new API client reads the root `.env`, independent of the working directory. After editing `.env`, click Ask again.

## Limitations

- 50 test questions on 4 guidelines; only averages per method are saved.
- The embedding model (`BAAI/bge-small-en-v1.5`) is English only, so Arabic search is not evaluated.
- Taxonomy labels come from automatic MeSH matching, not from expert review.
- All current sources are public; the `restricted` access level is only exercised in tests.
- The generated answers themselves are not evaluated.

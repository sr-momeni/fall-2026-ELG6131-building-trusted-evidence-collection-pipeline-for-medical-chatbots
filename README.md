# Trusted Evidence Collection for Medical Chatbots

ELG 6131 - e-Health, Fall 2026 - Group 6 (Salar Momeni, Farnaz Shokri)

Project #6. Pipeline that collects approved medical guidelines (hypertension,
type 2 diabetes, lipids), keeps track of their versions, cleans them, splits
them into passages with source/version/page info, and compares how different
preparation choices affect retrieval quality (Hit@5, P@5, R@5, MRR, nDCG@5).
It also measures how often outdated guideline text reaches the results with
and without version control, and flags near-duplicate passages.

## Setup

```
conda env create -f environment.yml
conda activate ehealth
```

## Folders

```
configs/          approved sources (the only manual input)
data/raw/         original pages + PDFs, never edited (not in git)
data/interim/     text per page from the PDFs (not in git)
data/processed/   cleaned text (not in git)
data/chunks/      passages for each chunking method (not in git)
data/index/       FAISS search index for each method (not in git)
data/corpus.db    SQLite database of documents + passages (not in git)
data/eval/        test questions + where the answers are
src/              pipeline code
tests/            automatic checks (version handling)
reports/          quality report and experiment results
```

## Pipeline

Run in this order:

```
python src\ingest.py         # download approved documents, versions   -> data/raw/
python src\extract.py        # PDF to text, page by page               -> data/interim/
python src\clean.py          # remove headers/footers/junk             -> data/processed/
python src\chunk.py          # split into passages, 4 methods          -> data/chunks/
python src\embed.py          # passages to vectors + index             -> data/index/
python src\evaluate.py       # score each chunking method              -> reports/
python src\version_check.py  # outdated results with/without filter    -> reports/
python src\duplicates.py     # find near-duplicate passages            -> reports/
python src\database.py       # documents + passages into SQLite        -> data/corpus.db
```

- `data/documents.csv` - every document version: title, dates, fingerprint, current/superseded
- `data/eval/questions.csv` - 50 test questions, one row per place the answer is
- `reports/quality_report.csv` - what cleaning removed from each document
- `reports/retrieval_results.csv` - Hit@5, P@5, R@5, MRR, nDCG@5 for each chunking method
- `reports/version_results.csv` - share of outdated results, version filter off vs on
- `reports/duplicates.csv` - near-duplicate passage pairs (5-word phrase overlap >= 50%)

To test version control, `configs/sources.yaml` also lists an older copy of
NICE NG136 (2019, from the web archive). It is marked superseded automatically.

Search only (no LLM), old versions are filtered out:

```
python src\search.py How should a diagnosis of hypertension be confirmed?
```

Tests:

```
pytest
```

## Demo

1. Put your Anthropic API key in a `.env` file in the project root:
   `ANTHROPIC_API_KEY=your-key`
2. Ask one question in the terminal:
   ```
   python src\demo.py What HbA1c target should most adults with type 2 diabetes aim for?
   ```
3. Or run the dashboard:
   ```
   streamlit run src/app.py
   ```
- **Library**: all guidelines with version, dates and status, data quality, near-duplicates
- **Ask**: pick a test question or write your own; answer written only from our
  guidelines, with sources (guideline, version, page)
- **Results**: chunking method scores and version safety results
Anthropic generation uses the official `anthropic` SDK and the standard Messages API. The default model is `claude-sonnet-5-5`, verified against [Anthropic's model overview](https://platform.claude.com/docs/en/models/overview). Configure `ANTHROPIC_MODEL` in the process environment or root `.env` to select another model. API usage is billed to your Anthropic account; model access and authentication require a live request to verify. Retrieval and evaluation remain local.

On this Windows checkout, launch with `.\.venv\python.exe -m streamlit run src/app.py` or `demo-local\demo.cmd app`. Store `.env` beside this README, not inside `.venv`. A nonempty process `ANTHROPIC_API_KEY` takes precedence; otherwise each new API client reads the root `.env` explicitly, independent of the working directory and the legacy `PYTHON_DOTENV_DISABLED` flag. File credentials are not cached or added to the process environment. After editing `.env`, click Ask again; restart any server that was running older code once to apply this loading fix.

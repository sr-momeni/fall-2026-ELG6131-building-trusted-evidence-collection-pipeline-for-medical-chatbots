# Medical RAG Evidence Pipeline

Reproducible pipeline for collecting, preparing, and evaluating traceable medical evidence for retrieval-augmented generation (RAG).

## Project status
Initial research scaffold. Text cleaning, fixed-word chunking, provenance records, and retrieval metrics provide small starting utilities. Source connectors, PDF parsing, embeddings, vector indexing, and the end-to-end pipeline are planned, not implemented.

## Objective
Build a versioned medical evidence corpus and study how preprocessing, chunking, metadata, embeddings, and retrieval strategies affect retrieval quality and traceability. Select one medical domain and obtain supervisor approval for sources before collection.

## Planned workflow

Approved sources → ingestion → extraction → cleaning/deduplication → provenance → chunking → embeddings/index → retrieval → evaluation.

## Quick start
Requires Python 3.11 or newer. Run from the repository root:
```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

## Repository layout
- `src/medical_rag/`: models and pipeline-stage modules.
- `tests/`: utility tests using synthetic text.
- `docs/`: architecture, source policy, evaluation plan, and roadmap.
- `configs/`: example pipeline settings and source registry.
- `data/{raw,interim,processed,metadata,benchmarks}/`: ignored local data placeholders.
- `experiments/`: run manifests and experiment notes.
- `reports/`: generated evaluation outputs (ignored by default).

## Research deliverables
1. Approved source registry and versioned evidence corpus with provenance.
2. Reproducible ingestion and evidence-preparation pipeline.
3. Controlled retrieval experiments and a documented benchmark.
4. Evaluation report; optional citation-grounded RAG demonstration.

This is a research project, not a clinical decision system. Do not commit patient data, credentials, or source documents without redistribution permission. See [source policy](docs/source-policy.md) and [evaluation plan](docs/evaluation.md).

## Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md). A software license has not yet been selected; third-party evidence retains its original rights.


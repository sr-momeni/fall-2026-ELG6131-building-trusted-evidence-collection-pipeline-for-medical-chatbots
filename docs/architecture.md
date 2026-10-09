# Architecture
Preserve immutable raw evidence and derive all later artifacts from a corpus manifest.

Each source document has a stable identifier, source URL, title, retrieval timestamp, original content hash, publication date (nullable), version (nullable), topic, type, terms, and review status. Changed content creates a new version rather than overwriting provenance.

Extraction should preserve page/section references. Store parser version and extraction warnings. Cleaning must preserve the raw extraction and record transformations. Link chunks to document versions and source locators; the current baseline only records word offsets in normalized text.

Index manifests should record corpus version, chunking configuration, embedding model/revision, index settings, and code revision. Retrieved evidence must resolve back to its original document and version.

Stage modules are intentionally separate. Network connectors, PDF extraction, embedding providers, index persistence, and orchestration remain to be implemented.


"""Core provenance records; unknown dates stay null rather than being inferred."""
from dataclasses import dataclass
from datetime import date, datetime

@dataclass(frozen=True)
class DocumentMetadata:
    document_id: str
    source: str
    title: str
    url: str
    retrieved_at: datetime
    content_sha256: str
    medical_topic: str
    document_type: str
    publication_date: date | None = None
    version: str | None = None
    review_status: str = "pending"
    license_or_terms: str | None = None


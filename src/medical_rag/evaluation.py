"""Binary-relevance retrieval metrics for unique ranked document IDs."""
def retrieval_metrics(ranked: list[str], relevant: set[str], k: int = 5) -> dict[str, float]:
    """Precision uses denominator k; reciprocal rank is truncated at k.
    
    Deduplicate repeated document hits before scoring at document level.
    Queries without known relevant documents must be reviewed, not scored.
    """
    if k <= 0:
        raise ValueError("k must be positive.")
    if not relevant:
        raise ValueError("At least one judged relevant document is required.")
    if len(set(ranked)) != len(ranked):
        raise ValueError("Ranked IDs must be unique.")
    hits = [i for i, doc in enumerate(ranked[:k], 1) if doc in relevant]
    return {"precision_at_k": len(hits) / k,
            "recall_at_k": len(hits) / len(relevant),
            "reciprocal_rank_at_k": 1 / hits[0] if hits else 0.0}


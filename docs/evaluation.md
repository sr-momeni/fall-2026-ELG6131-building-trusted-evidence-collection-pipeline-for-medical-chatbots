# Evaluation plan
Research question: how do evidence-preparation choices affect retrieval quality and traceability?

Create a reviewed query set with document-level relevance judgments and a written labeling rubric. Keep development and held-out evaluation queries separate. Resolve disagreements and document unanswerable queries separately.

Start with a lexical retrieval baseline, then compare one change at a time: fixed vs section-aware chunking, chunk size/overlap, embedding model, and metadata filtering. Keep corpus version and query set fixed across comparable runs. Avoid duplicate or near-duplicate document leakage.

Report Precision@K, Recall@K, MRR@K, and planned nDCG@K, plus citation completeness, latency, and failure examples. The current utility implements per-query binary precision, recall, and reciprocal rank only. Aggregate MRR across eligible queries; implement graded nDCG after selecting a relevance scale.

Record code revision, corpus hash, source registry version, configuration, model revision, random seed, hardware, and timings in every run manifest. Report uncertainty and limitations; retrieval scores do not establish clinical safety.


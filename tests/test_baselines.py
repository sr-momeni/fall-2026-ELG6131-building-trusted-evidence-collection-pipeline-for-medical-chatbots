import unittest
from medical_rag.chunking import chunk_text
from medical_rag.cleaning import normalize_whitespace
from medical_rag.evaluation import retrieval_metrics

class BaselineTests(unittest.TestCase):
    def test_cleaning_preserves_content(self):
        self.assertEqual(normalize_whitespace("  Dose:\n5 mg.\t"), "Dose: 5 mg.")

    def test_chunk_overlap_and_provenance(self):
        chunks = chunk_text("a b c d e f", "doc-v1", size=4, overlap=2)
        self.assertEqual([c.text for c in chunks], ["a b c d", "c d e f"])
        self.assertEqual([(c.start_word, c.end_word) for c in chunks], [(0, 4), (2, 6)])
        self.assertTrue(all(c.document_id == "doc-v1" for c in chunks))

    def test_empty_and_invalid_chunking(self):
        self.assertEqual(chunk_text("", "doc"), [])
        with self.assertRaises(ValueError):
            chunk_text("text", "doc", 2, 2)

    def test_known_ranking(self):
        scores = retrieval_metrics(["x", "a", "b"], {"a", "b", "c"}, 3)
        self.assertAlmostEqual(scores["precision_at_k"], 2/3)
        self.assertAlmostEqual(scores["recall_at_k"], 2/3)
        self.assertEqual(scores["reciprocal_rank_at_k"], 0.5)

    def test_metric_validation(self):
        for ranked, relevant, k in [(["a", "a"], {"a"}, 2), ([], set(), 2), ([], {"a"}, 0)]:
            with self.assertRaises(ValueError):
                retrieval_metrics(ranked, relevant, k)

if __name__ == "__main__":
    unittest.main()


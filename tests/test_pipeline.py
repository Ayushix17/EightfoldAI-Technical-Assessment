from pathlib import Path
import unittest

from src.main import run


BASE_DIR = Path(__file__).resolve().parents[1]


class PipelineTest(unittest.TestCase):
    def test_pipeline_writes_projected_output(self):
        canonical_records, projected_records = run(BASE_DIR)
        self.assertTrue(canonical_records)
        self.assertTrue(projected_records)
        self.assertTrue((BASE_DIR / "output" / "profiles.json").exists())
        sample = projected_records[0]
        self.assertIn("candidate_id", sample)
        self.assertIn("overall_confidence", sample)
        self.assertIn("provenance", sample)


if __name__ == "__main__":
    unittest.main()

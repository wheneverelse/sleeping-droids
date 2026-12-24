import json
from pathlib import Path
import tempfile
import unittest

from triage import summarize


class Reports(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "export.json"
        self.report = dict(schema=1, model="Odin3", scene="Follow Naz", symptom="Slow frames",
                           samples=[dict(fps=60, cpu=25, gpu=None)] * 10 + [dict(fps=8, cpu=55, gpu=None)] * 10)

    def test_duplicate_and_missing_gpu(self):
        self.path.write_text(json.dumps([self.report]))
        result = summarize([self.path, self.path])
        for expected in ("Odin3 (1)", "SD-001", "FPS median 8.0", "GPU median N/A"):
            self.assertIn(expected, result)

    def test_invalid_sample(self):
        self.report["samples"][0]["cpu"] = 110
        self.path.write_text(json.dumps([self.report]))
        with self.assertRaises(ValueError):
            summarize([self.path])

    def test_log_privacy(self):
        log = self.path.with_suffix(".log")
        log.write_text("ERROR shader failure at private-location")
        result = summarize([log])
        self.assertIn("shader 1", result)
        self.assertNotIn("private-location", result)


if __name__ == "__main__":
    unittest.main()

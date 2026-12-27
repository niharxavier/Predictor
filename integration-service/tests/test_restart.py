"""Check real process exits against the published synthetic restart trace."""
import json
from pathlib import Path
import unittest

from scripts.restart_trace import scenario


class RestartTests(unittest.TestCase):
    def test_restart_at_report_boundaries(self):
        fixture = Path(__file__).parent / "fixtures" / "restart_trace.json"
        expected = json.loads(fixture.read_text(encoding="utf-8"))
        self.assertEqual(len(expected), 3)
        for index, step in enumerate(("run", "generate_report", "fetch_report")):
            with self.subTest(step=step):
                trace = scenario(step)
                self.assertEqual(trace["second_process"][0].split()[0], step)
                self.assertEqual(trace["published_reports"], 1)
                self.assertEqual(trace["duplicate_submission_steps"], [])
                self.assertEqual(trace, expected[index])

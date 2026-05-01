from __future__ import annotations

import unittest
from pathlib import Path

from incident_agent.connectors.filesystem import list_cases
from incident_agent.orchestrator import IncidentOrchestrator


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "sample_incidents"


class PipelineTests(unittest.TestCase):
    def test_list_cases(self) -> None:
        cases = list_cases(DATA)
        self.assertGreaterEqual(len(cases), 2)
        self.assertIn("payment_timeout", {item["slug"] for item in cases})

    def test_payment_timeout_analysis_has_root_cause_and_actions(self) -> None:
        report = IncidentOrchestrator().analyze(DATA / "payment_timeout")
        data = report.to_dict()
        self.assertEqual(data["case_id"], "INC-2026-0429-001")
        self.assertGreaterEqual(len(data["hypotheses"]), 3)
        self.assertGreaterEqual(len(data["actions"]), 5)
        self.assertIn("Database connection pool", data["hypotheses"][0]["title"])
        self.assertIn("report_markdown", data["artifacts"])

    def test_checkout_case_prefers_cache_auth_hypothesis(self) -> None:
        report = IncidentOrchestrator().analyze(DATA / "checkout_5xx")
        titles = [item.title for item in report.hypotheses[:2]]
        self.assertTrue(any("Cache" in title or "authorization" in title for title in titles))


if __name__ == "__main__":
    unittest.main()


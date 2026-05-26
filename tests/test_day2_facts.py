from __future__ import annotations

import unittest

from doc_agent.scanning.facts import bounded_fact_report, filter_facts
from doc_agent.scanning.repo_scanner import scan_repo

from tests.test_day1_scan import FIXTURES


class Day2FactTests(unittest.TestCase):
    def test_cli_fixture_extracts_command_option_and_entry_point(self) -> None:
        result = scan_repo(FIXTURES / "python_cli_stale_docs")

        facts_by_kind = {}
        for fact in result.facts:
            facts_by_kind.setdefault(fact.kind, set()).add(fact.name)

        self.assertIn("run", facts_by_kind["cli_command"])
        self.assertIn("--profile", facts_by_kind["cli_option"])
        self.assertIn("stalecli", facts_by_kind["entry_point"])

        profile = next(fact for fact in result.facts if fact.kind == "cli_option" and fact.name == "--profile")
        self.assertEqual(profile.relative_path, "stalecli/cli.py")
        self.assertIn("default='dev'", profile.value or "")
        self.assertGreaterEqual(profile.confidence, 0.8)
        self.assertTrue(profile.evidence)

    def test_api_fixture_marks_all_export_as_high_confidence_public_api(self) -> None:
        result = scan_repo(FIXTURES / "python_api_stale_docs")

        public_facts = [
            fact
            for fact in result.facts
            if fact.kind == "public_api" and fact.qualified_name == "staleapi.client.connect"
        ]

        self.assertEqual(len(public_facts), 1)
        self.assertEqual(public_facts[0].signature, "connect(url, timeout=30)")
        self.assertGreaterEqual(public_facts[0].confidence, 0.9)
        self.assertIn("__all__", public_facts[0].reason)

    def test_facts_are_filterable_and_bounded(self) -> None:
        result = scan_repo(FIXTURES / "python_cli_stale_docs")

        cli_options = filter_facts(result.facts, kind="cli_option", module="stalecli.cli")
        self.assertEqual({fact.name for fact in cli_options}, {"--profile"})

        report = bounded_fact_report(result.facts, limit=2)
        self.assertEqual(len(report.facts), 2)
        self.assertEqual(report.omitted_count, len(result.facts) - 2)


if __name__ == "__main__":
    unittest.main()

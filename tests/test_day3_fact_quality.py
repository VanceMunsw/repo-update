from __future__ import annotations

import unittest

from doc_agent.scanning.facts import summarize_facts
from doc_agent.scanning.repo_scanner import scan_repo

from tests.test_day1_scan import FIXTURES


class Day3FactQualityTests(unittest.TestCase):
    def test_click_and_typer_cli_surfaces_are_extracted(self) -> None:
        result = scan_repo(FIXTURES / "python_cli_frameworks")

        cli_commands = {fact.name for fact in result.facts if fact.kind == "cli_command"}
        cli_options = {fact.name for fact in result.facts if fact.kind == "cli_option"}

        self.assertIn("deploy", cli_commands)
        self.assertIn("serve", cli_commands)
        self.assertIn("--profile", cli_options)
        self.assertIn("--host", cli_options)
        self.assertIn("--port", cli_options)

    def test_command_handlers_are_classified_separately_from_public_api(self) -> None:
        result = scan_repo(FIXTURES / "python_cli_frameworks")

        handlers = [fact for fact in result.facts if fact.kind == "cli_handler"]
        public_api_names = {fact.name for fact in result.facts if fact.kind == "public_api"}

        self.assertEqual({fact.name for fact in handlers}, {"cmd_auth"})
        self.assertEqual(handlers[0].value, "command=auth, handler=cliframeworks.commands.cmd_auth")
        self.assertNotIn("cmd_auth", public_api_names)

    def test_env_vars_and_config_keys_are_extracted(self) -> None:
        result = scan_repo(FIXTURES / "python_cli_frameworks")

        env_vars = {fact.name for fact in result.facts if fact.kind == "env_var"}
        config_keys = {fact.name for fact in result.facts if fact.kind == "config_key"}

        self.assertEqual(env_vars, {"FRAMEWORK_MODE", "FRAMEWORK_REGION", "FRAMEWORK_TOKEN"})
        self.assertIn("profile", config_keys)
        self.assertIn("timeout", config_keys)
        self.assertIn("api_url", config_keys)
        self.assertIn("retries", config_keys)

    def test_fact_summary_counts_by_kind(self) -> None:
        result = scan_repo(FIXTURES / "python_cli_frameworks")
        summary = summarize_facts(result.facts)

        self.assertEqual(summary.total_count, len(result.facts))
        self.assertGreaterEqual(summary.counts_by_kind["cli_command"], 2)
        self.assertGreaterEqual(summary.counts_by_kind["cli_option"], 3)
        self.assertGreaterEqual(summary.counts_by_kind["env_var"], 3)


if __name__ == "__main__":
    unittest.main()

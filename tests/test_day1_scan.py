from __future__ import annotations

import unittest
from pathlib import Path

from doc_agent.docs.selector import select_documents
from doc_agent.scanning.repo_scanner import scan_repo


FIXTURES = Path(__file__).parent / "fixtures" / "repos"


class Day1ScanTests(unittest.TestCase):
    def test_prompt_markdown_is_excluded(self) -> None:
        repo = FIXTURES / "python_prompt_exclusion"
        candidates, excluded = select_documents(repo)

        candidate_paths = {doc.relative_path for doc in candidates}
        excluded_paths = {doc.relative_path for doc in excluded}

        self.assertIn("README.md", candidate_paths)
        self.assertIn("docs/usage.md", candidate_paths)
        self.assertIn("docs/agent_prompt.md", excluded_paths)
        self.assertIn("prompts/system.md", excluded_paths)

    def test_python_scanner_extracts_cli_symbols(self) -> None:
        repo = FIXTURES / "python_cli_stale_docs"
        result = scan_repo(repo)

        qualified_names = {
            symbol.qualified_name
            for py_file in result.python_files
            for symbol in py_file.symbols
        }

        self.assertIn("stalecli.cli.main", qualified_names)
        self.assertIn("stalecli.cli.build_parser", qualified_names)

    def test_python_scanner_extracts_api_signature(self) -> None:
        repo = FIXTURES / "python_api_stale_docs"
        result = scan_repo(repo)

        signatures = {
            symbol.qualified_name: symbol.signature
            for py_file in result.python_files
            for symbol in py_file.symbols
        }

        self.assertEqual(signatures["staleapi.client.connect"], "connect(url, timeout=30)")


if __name__ == "__main__":
    unittest.main()


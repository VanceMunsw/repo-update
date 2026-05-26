from __future__ import annotations

from pathlib import Path

from doc_agent.core.models import RepoScanResult
from doc_agent.docs.selector import select_documents
from doc_agent.scanning.facts import extract_repo_facts
from doc_agent.scanning.file_tree import scan_file_tree
from doc_agent.scanning.python_scanner import scan_python_repo


def scan_repo(repo_path: str | Path) -> RepoScanResult:
    path = Path(repo_path).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"Repository path does not exist: {path}")
    if not path.is_dir():
        raise NotADirectoryError(f"Repository path is not a directory: {path}")

    candidates, excluded = select_documents(path)
    python_files = scan_python_repo(path)
    return RepoScanResult(
        repo_path=path,
        file_tree=scan_file_tree(path),
        document_candidates=candidates,
        excluded_documents=excluded,
        python_files=python_files,
        facts=extract_repo_facts(path, python_files),
    )

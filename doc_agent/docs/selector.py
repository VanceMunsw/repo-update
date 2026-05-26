from __future__ import annotations

import re
from pathlib import Path

from doc_agent.core.models import DocumentCandidate, ExcludedDocument
from doc_agent.scanning.file_tree import DEFAULT_IGNORED_DIRS


EXCLUDED_FILENAMES = {
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "LICENSE.md",
}

EXCLUDED_PATH_PARTS = {
    "examples",
    "fixtures",
    "prompts",
    "templates",
    "testdata",
}

PROMPT_CONTENT_PATTERNS = [
    re.compile(r"\bsystem prompt\b", re.IGNORECASE),
    re.compile(r"\bdeveloper message\b", re.IGNORECASE),
    re.compile(r"\byou are an ai\b", re.IGNORECASE),
    re.compile(r"<\s*(context|instructions|system|user)\s*>", re.IGNORECASE),
    re.compile(r"\{\{\s*[\w.-]+\s*\}\}"),
]


def select_documents(repo_path: Path) -> tuple[list[DocumentCandidate], list[ExcludedDocument]]:
    repo_path = repo_path.resolve()
    candidates: list[DocumentCandidate] = []
    excluded: list[ExcludedDocument] = []

    for path in sorted(repo_path.rglob("*.md")):
        if any(part in DEFAULT_IGNORED_DIRS for part in path.parts):
            continue

        relative_path = path.relative_to(repo_path).as_posix()
        include_reason = include_reason_for(relative_path)
        exclude_reason = exclude_reason_for(path, relative_path)

        if include_reason is None:
            if exclude_reason:
                excluded.append(ExcludedDocument(path, relative_path, exclude_reason))
            continue

        if exclude_reason:
            excluded.append(ExcludedDocument(path, relative_path, exclude_reason))
            continue

        prompt_reason = prompt_like_content_reason(path)
        if prompt_reason:
            excluded.append(ExcludedDocument(path, relative_path, prompt_reason))
            continue

        candidates.append(DocumentCandidate(path, relative_path, include_reason))

    return candidates, excluded


def include_reason_for(relative_path: str) -> str | None:
    normalized = relative_path.replace("\\", "/")
    if normalized == "README.md":
        return "root README.md is in the default documentation scope"
    if normalized.startswith("docs/"):
        return "markdown under docs/ is in the default documentation scope"
    return None


def exclude_reason_for(path: Path, relative_path: str) -> str | None:
    normalized = relative_path.replace("\\", "/")
    parts = {part.lower() for part in Path(normalized).parts}
    name = path.name

    if name in EXCLUDED_FILENAMES:
        return f"{name} is excluded from source-doc synchronization by default"
    if any(part in EXCLUDED_PATH_PARTS for part in parts):
        return "path is under an excluded examples/fixtures/prompts/templates/testdata area"
    if "prompt" in name.lower() or any("prompt" in part for part in parts):
        return "path looks like a prompt/template markdown file"
    return None


def prompt_like_content_reason(path: Path) -> str | None:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return "file could not be read as UTF-8 markdown"

    sample = text[:8000]
    for pattern in PROMPT_CONTENT_PATTERNS:
        if pattern.search(sample):
            return "content looks like an LLM prompt or template"

    placeholder_count = len(re.findall(r"\{[A-Za-z_][\w.-]*\}", sample))
    role_markers = len(re.findall(r"^\s*(system|developer|user|assistant)\s*:", sample, re.I | re.M))
    if placeholder_count >= 5:
        return "content has many template placeholders"
    if role_markers >= 3:
        return "content has repeated chat role markers"
    return None

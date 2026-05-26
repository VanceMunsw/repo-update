from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


@dataclass(frozen=True)
class DocumentCandidate:
    path: Path
    relative_path: str
    reason: str


@dataclass(frozen=True)
class ExcludedDocument:
    path: Path
    relative_path: str
    reason: str


@dataclass(frozen=True)
class ImportInfo:
    module: str | None
    name: str | None
    alias: str | None
    line: int


@dataclass(frozen=True)
class SourceSymbol:
    name: str
    qualified_name: str
    kind: Literal["module", "class", "function", "method"]
    file: Path
    relative_path: str
    line_start: int
    line_end: int | None
    signature: str | None = None
    docstring: str | None = None


@dataclass(frozen=True)
class SourceEvidence:
    file: Path
    relative_path: str
    line_start: int | None
    line_end: int | None
    snippet: str
    reason: str


@dataclass(frozen=True)
class RepoFact:
    kind: Literal[
        "public_api",
        "cli_command",
        "cli_handler",
        "cli_option",
        "entry_point",
        "env_var",
        "config_key",
    ]
    name: str
    qualified_name: str
    module: str | None
    file: Path
    relative_path: str
    line_start: int | None
    line_end: int | None
    signature: str | None = None
    value: str | None = None
    confidence: float = 0.5
    priority: int = 3
    reason: str = ""
    evidence: list[SourceEvidence] = field(default_factory=list)


@dataclass(frozen=True)
class PythonFileScan:
    path: Path
    relative_path: str
    module_name: str
    symbols: list[SourceSymbol] = field(default_factory=list)
    imports: list[ImportInfo] = field(default_factory=list)
    explicit_all: list[str] = field(default_factory=list)
    re_exports: list[str] = field(default_factory=list)
    error: str | None = None


@dataclass(frozen=True)
class FileTreeEntry:
    path: Path
    relative_path: str
    kind: Literal["file", "dir"]
    size: int | None = None


@dataclass(frozen=True)
class RepoScanResult:
    repo_path: Path
    file_tree: list[FileTreeEntry]
    document_candidates: list[DocumentCandidate]
    excluded_documents: list[ExcludedDocument]
    python_files: list[PythonFileScan]
    facts: list[RepoFact] = field(default_factory=list)

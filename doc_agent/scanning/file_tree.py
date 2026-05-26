from __future__ import annotations

from pathlib import Path

from doc_agent.core.models import FileTreeEntry


DEFAULT_IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "site-packages",
    "venv",
}


def should_skip_dir(path: Path) -> bool:
    return path.name in DEFAULT_IGNORED_DIRS


def scan_file_tree(repo_path: Path) -> list[FileTreeEntry]:
    repo_path = repo_path.resolve()
    entries: list[FileTreeEntry] = []

    def walk(path: Path) -> None:
        try:
            children = sorted(path.iterdir(), key=lambda item: (item.is_file(), item.name.lower()))
        except OSError:
            return

        for child in children:
            if child.is_dir() and should_skip_dir(child):
                continue

            relative_path = child.relative_to(repo_path).as_posix()
            if child.is_dir():
                entries.append(FileTreeEntry(path=child, relative_path=relative_path, kind="dir"))
                walk(child)
            elif child.is_file():
                size = child.stat().st_size
                entries.append(
                    FileTreeEntry(path=child, relative_path=relative_path, kind="file", size=size)
                )

    walk(repo_path)
    return entries


from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from doc_agent.docs.selector import select_documents
from doc_agent.scanning.file_tree import scan_file_tree
from doc_agent.scanning.python_scanner import scan_python_repo
from doc_agent.scanning.repo_scanner import scan_repo


def print_docs(repo_path: Path) -> None:
    candidates, excluded = select_documents(repo_path)

    print("[document candidates]")
    for doc in candidates:
        print(f"+ {doc.relative_path} | {doc.reason}")
    if not candidates:
        print("none")

    print()
    print("[excluded markdown]")
    for doc in excluded:
        print(f"- {doc.relative_path} | {doc.reason}")
    if not excluded:
        print("none")


def print_tree(repo_path: Path, limit: int) -> None:
    entries = scan_file_tree(repo_path)

    print(f"[file tree: showing {min(len(entries), limit)} of {len(entries)}]")
    for entry in entries[:limit]:
        size = "" if entry.size is None else f" ({entry.size} bytes)"
        print(f"{entry.kind:4} {entry.relative_path}{size}")
    if len(entries) > limit:
        print(f"... {len(entries) - limit} more")


def print_python(repo_path: Path, max_files: int, max_symbols: int) -> None:
    scans = scan_python_repo(repo_path)

    print(f"[python files: showing {min(len(scans), max_files)} of {len(scans)}]")
    for py_file in scans[:max_files]:
        if py_file.error:
            print(f"* {py_file.relative_path} | ERROR: {py_file.error}")
            continue

        print(f"* {py_file.relative_path} | module={py_file.module_name}")
        symbols = [symbol for symbol in py_file.symbols if symbol.kind != "module"]
        for symbol in symbols[:max_symbols]:
            signature = f" | {symbol.signature}" if symbol.signature else ""
            print(
                f"  - {symbol.kind:8} {symbol.qualified_name}{signature} "
                f"| line {symbol.line_start}"
            )
        if len(symbols) > max_symbols:
            print(f"  ... {len(symbols) - max_symbols} more symbols")


def print_repo_summary(repo_path: Path) -> None:
    result = scan_repo(repo_path)
    print("[scan_repo summary]")
    print(f"repo_path: {result.repo_path}")
    print(f"file_tree entries: {len(result.file_tree)}")
    print(f"document candidates: {len(result.document_candidates)}")
    print(f"excluded markdown: {len(result.excluded_documents)}")
    print(f"python files: {len(result.python_files)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Manual Day 1 acceptance helper.")
    parser.add_argument("repo_path", help="Target repository path to scan.")
    parser.add_argument(
        "--section",
        choices=["all", "summary", "docs", "tree", "python"],
        default="all",
        help="Which Day 1 function output to print.",
    )
    parser.add_argument("--tree-limit", type=int, default=120)
    parser.add_argument("--max-python-files", type=int, default=80)
    parser.add_argument("--max-symbols", type=int, default=20)
    args = parser.parse_args()

    repo_path = Path(args.repo_path).expanduser().resolve()
    if not repo_path.exists():
        raise FileNotFoundError(f"Repository path does not exist: {repo_path}")
    if not repo_path.is_dir():
        raise NotADirectoryError(f"Repository path is not a directory: {repo_path}")

    if args.section in {"all", "summary"}:
        print_repo_summary(repo_path)
        print()
    if args.section in {"all", "docs"}:
        print_docs(repo_path)
        print()
    if args.section in {"all", "tree"}:
        print_tree(repo_path, args.tree_limit)
        print()
    if args.section in {"all", "python"}:
        print_python(repo_path, args.max_python_files, args.max_symbols)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from doc_agent.scanning.repo_scanner import scan_repo
from doc_agent.scanning.facts import bounded_fact_report, filter_facts


def main() -> int:
    parser = argparse.ArgumentParser(description="Debug Day 1 repository scan output.")
    parser.add_argument("repo_path", help="Path to the repository to scan.")
    parser.add_argument("--max-docs", type=int, default=80, help="Maximum docs to print per section.")
    parser.add_argument("--max-python-files", type=int, default=80, help="Maximum Python files to print.")
    parser.add_argument("--max-symbols", type=int, default=12, help="Maximum symbols to print per file.")
    parser.add_argument("--max-facts", type=int, default=80, help="Maximum repo facts to print.")
    parser.add_argument("--fact-kind", help="Only print repo facts of this kind.")
    parser.add_argument("--fact-module", help="Only print repo facts from this module/package.")
    parser.add_argument("--min-confidence", type=float, help="Only print repo facts at or above this confidence.")
    parser.add_argument("--fact-path", help="Only print repo facts whose relative path contains this text.")
    args = parser.parse_args()

    result = scan_repo(Path(args.repo_path))
    print(f"Repo: {result.repo_path}")
    print(
        "Summary: "
        f"{len(result.file_tree)} file tree entries, "
        f"{len(result.document_candidates)} document candidates, "
        f"{len(result.excluded_documents)} excluded markdown files, "
        f"{len(result.python_files)} Python files, "
        f"{len(result.facts)} repo facts"
    )
    print()

    print("Document candidates:")
    for doc in result.document_candidates[: args.max_docs]:
        print(f"  + {doc.relative_path} ({doc.reason})")
    if not result.document_candidates:
        print("  none")
    if len(result.document_candidates) > args.max_docs:
        print(f"  ... {len(result.document_candidates) - args.max_docs} more")
    print()

    print("Excluded markdown:")
    for doc in result.excluded_documents[: args.max_docs]:
        print(f"  - {doc.relative_path} ({doc.reason})")
    if not result.excluded_documents:
        print("  none")
    if len(result.excluded_documents) > args.max_docs:
        print(f"  ... {len(result.excluded_documents) - args.max_docs} more")
    print()

    print("Python files:")
    for py_file in result.python_files[: args.max_python_files]:
        status = f"ERROR: {py_file.error}" if py_file.error else f"{len(py_file.symbols)} symbols"
        print(f"  * {py_file.relative_path} ({status})")
        printed_symbols = 0
        for symbol in py_file.symbols:
            if symbol.kind == "module":
                continue
            if printed_symbols >= args.max_symbols:
                remaining = len([item for item in py_file.symbols if item.kind != "module"]) - printed_symbols
                print(f"      ... {remaining} more symbols")
                break
            sig = f" {symbol.signature}" if symbol.signature else ""
            print(f"      - {symbol.kind}: {symbol.qualified_name}{sig} @ line {symbol.line_start}")
            printed_symbols += 1
    if len(result.python_files) > args.max_python_files:
        print(f"  ... {len(result.python_files) - args.max_python_files} more Python files")
    print()

    facts = filter_facts(
        result.facts,
        kind=args.fact_kind,
        module=args.fact_module,
        min_confidence=args.min_confidence,
        path_contains=args.fact_path,
    )
    fact_report = bounded_fact_report(facts, args.max_facts)
    print(f"Repo facts: showing {len(fact_report.facts)} of {fact_report.total_count}")
    for fact in fact_report.facts:
        location = f"{fact.relative_path}"
        if fact.line_start is not None:
            location += f":{fact.line_start}"
        details = f" | {fact.signature}" if fact.signature else ""
        if fact.value:
            details += f" | {fact.value}"
        print(
            f"  - {fact.kind}: {fact.name}{details} "
            f"| confidence={fact.confidence:.2f} priority={fact.priority} "
            f"| {location} | {fact.reason}"
        )
    if not fact_report.facts:
        print("  none")
    if fact_report.omitted_count:
        print(f"  ... {fact_report.omitted_count} more repo facts omitted")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

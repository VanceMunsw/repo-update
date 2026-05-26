from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from doc_agent.scanning.facts import bounded_fact_report, filter_facts, summarize_facts
from doc_agent.scanning.repo_scanner import scan_repo


def main() -> int:
    parser = argparse.ArgumentParser(description="Debug structured repository facts.")
    parser.add_argument("repo_path", help="Path to the repository to scan.")
    parser.add_argument("--kind", help="Only print facts of this kind.")
    parser.add_argument("--module", help="Only print facts from this module/package.")
    parser.add_argument("--path", help="Only print facts whose relative path contains this text.")
    parser.add_argument("--min-confidence", type=float, help="Only print facts at or above this confidence.")
    parser.add_argument("--limit", type=int, default=80, help="Maximum facts to print.")
    parser.add_argument("--summary", action="store_true", help="Print fact counts by kind before details.")
    args = parser.parse_args()

    result = scan_repo(Path(args.repo_path))
    facts = filter_facts(
        result.facts,
        kind=args.kind,
        module=args.module,
        min_confidence=args.min_confidence,
        path_contains=args.path,
    )

    print(f"Repo: {result.repo_path}")
    if args.summary:
        summary = summarize_facts(facts)
        print(f"Fact summary: {summary.total_count} facts")
        for kind, count in summary.counts_by_kind.items():
            print(f"  {kind}: {count}")
        print()

    report = bounded_fact_report(facts, args.limit)
    print(f"Repo facts: showing {len(report.facts)} of {report.total_count}")
    for fact in report.facts:
        location = fact.relative_path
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
        for evidence in fact.evidence[:1]:
            if evidence.snippet:
                one_line = " ".join(evidence.snippet.split())
                print(f"      evidence: {one_line[:180]}")
    if not report.facts:
        print("  none")
    if report.omitted_count:
        print(f"  ... {report.omitted_count} more repo facts omitted")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

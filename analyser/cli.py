"""Command-line interface.

Examples:
    python -m analyser.cli --resume samples/sample_resume.txt \
        --jd samples/sample_jd.txt
    python -m analyser.cli --resume resume.pdf --jd jd.txt --json
"""

from __future__ import annotations

import argparse
import json
import sys

from .analyse import AnalysisReport, analyse
from .storage import save_analysis
from .text import read_document


def _format_human(report: AnalysisReport) -> str:
    lines = [
        f"Overall score: {report.score:.1f} / 100",
        "  Skill coverage   "
        f"{report.score_breakdown['skill_coverage']:5.1f} / 60"
        f"  ({report.skill_coverage:.0%} of JD skills matched)",
        "  Text similarity  "
        f"{report.score_breakdown['text_similarity']:5.1f} / 25"
        f"  (TF-IDF cosine {report.text_similarity:.3f})",
        f"  Completeness     {report.score_breakdown['completeness']:5.1f} / 15",
        "",
        f"Matched skills ({len(report.matched_skills)}): "
        + (", ".join(report.matched_skills) or "none"),
        f"Missing skills ({len(report.missing_skills)}): "
        + (", ".join(report.missing_skills) or "none"),
        f"Extra resume skills ({len(report.extra_skills)}): "
        + (", ".join(report.extra_skills) or "none"),
        "",
        "Sections detected: "
        + ", ".join(
            name for name, present in report.sections.items() if present
        ),
        "Contact found: "
        + ", ".join(key for key, value in report.contact.items() if value),
        "",
        "Suggestions:",
    ]
    lines.extend(f"  - {suggestion}" for suggestion in report.suggestions)
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    parser = argparse.ArgumentParser(
        prog="ai-resume-analyser",
        description="Analyse a resume against a job description.",
    )
    parser.add_argument("--resume", required=True, help="Resume file (.txt, .md or .pdf)")
    parser.add_argument("--jd", required=True, help="Job description file (.txt or .md)")
    parser.add_argument("--json", action="store_true", help="Print the report as JSON")
    parser.add_argument(
        "--save",
        action="store_true",
        help="Also save the report to MongoDB (needs MONGODB_URI and pymongo)",
    )
    args = parser.parse_args(argv)

    try:
        report = analyse(read_document(args.resume), read_document(args.jd))
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.save:
        saved = save_analysis(report.to_dict())
        print(
            "Saved to MongoDB." if saved else "MongoDB not configured; nothing saved.",
            file=sys.stderr,
        )

    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(_format_human(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

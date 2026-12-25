import argparse
import json
import sys
from pathlib import Path

from .cases import load_cases
from .checker import GROUNDED, check_answer


def print_report(report):
    print(f"Overall: {report.overall}")
    for result in report.claims:
        print(f"  [{result.verdict}] {result.claim}")
        print(f"      why: {result.reason}")
        if result.evidence:
            print(f"      reference: {result.evidence}")
    for fact in report.missing_facts:
        print(f"  [left_out] {fact}")


def run_demo():
    reference, cases = load_cases()
    passed = 0
    for case in cases:
        report = check_answer(reference, case["answer"], case.get("required_facts", []))
        matches = (
            report.overall == case["expected_overall"]
            and [r.verdict for r in report.claims] == case["expected_claims"]
            and report.missing_facts == case.get("expected_missing", [])
        )
        passed += matches
        print(f"=== {case['name']}: {'as expected' if matches else 'UNEXPECTED'} ===")
        print_report(report)
        print()
    print(f"{passed} of {len(cases)} cases matched their expected verdicts")
    return 0 if passed == len(cases) else 1


def run_check(args):
    try:
        reference = Path(args.reference).read_text(encoding="utf-8-sig")
        if args.answer_file:
            answer = Path(args.answer_file).read_text(encoding="utf-8-sig")
        else:
            answer = args.answer
        report = check_answer(reference, answer, args.require)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print_report(report)
    return 0 if report.overall == GROUNDED and not report.missing_facts else 1


def build_parser():
    parser = argparse.ArgumentParser(
        prog="grounded",
        description="Check which parts of an answer a reference text supports.",
    )
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("demo", help="run the bundled example cases (default)")
    check = commands.add_parser("check", help="check your own answer")
    check.add_argument("--reference", required=True, help="path to the reference text")
    source = check.add_mutually_exclusive_group(required=True)
    source.add_argument("--answer", help="answer text")
    source.add_argument("--answer-file", help="path to the answer text")
    check.add_argument(
        "--require",
        action="append",
        default=[],
        metavar="FACT",
        help="fact the answer must include; repeat for more",
    )
    check.add_argument("--json", action="store_true", help="print JSON")
    return parser


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    args = build_parser().parse_args(argv)
    return run_check(args) if args.command == "check" else run_demo()

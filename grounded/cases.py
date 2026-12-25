import json
from pathlib import Path

CASES_DIR = Path(__file__).resolve().parent.parent / "cases"


def load_cases():
    reference = (CASES_DIR / "policy.txt").read_text(encoding="utf-8")
    cases = json.loads((CASES_DIR / "cases.json").read_text(encoding="utf-8"))
    return reference, cases

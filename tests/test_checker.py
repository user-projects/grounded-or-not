import contextlib
import io
import unittest

from grounded import check_answer
from grounded.cases import load_cases
from grounded.cli import main

REFERENCE, CASES = load_cases()


def first_verdict(answer):
    return check_answer(REFERENCE, answer).claims[0].verdict


class BundledCases(unittest.TestCase):
    def test_every_case_gets_its_expected_verdicts(self):
        for case in CASES:
            with self.subTest(case=case["name"]):
                report = check_answer(
                    REFERENCE, case["answer"], case.get("required_facts", [])
                )
                self.assertEqual(report.overall, case["expected_overall"])
                self.assertEqual(
                    [r.verdict for r in report.claims], case["expected_claims"]
                )
                self.assertEqual(
                    report.missing_facts, case.get("expected_missing", [])
                )


class SmallChanges(unittest.TestCase):
    def test_one_invented_word_is_named(self):
        result = check_answer(REFERENCE, "Return shipping is free.").claims[0]
        self.assertEqual(result.verdict, "partial")
        self.assertEqual(result.missing, ["free"])

    def test_wrong_number_is_a_contradiction(self):
        self.assertEqual(first_verdict("Orders over $100 ship free."), "contradicted")

    def test_flipped_negation_is_a_contradiction(self):
        self.assertEqual(first_verdict("Gift cards are refundable."), "contradicted")

    def test_matching_negation_is_supported(self):
        self.assertEqual(first_verdict("Gift cards aren't refundable."), "supported")

    def test_within_is_not_after(self):
        self.assertEqual(
            first_verdict("Unused items can be returned after 30 days."), "partial"
        )


class CommandLine(unittest.TestCase):
    def test_missing_file_is_a_clean_error(self):
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            code = main(["check", "--reference", "missing.txt", "--answer", "Hi"])
        self.assertEqual(code, 2)
        self.assertIn("error:", errors.getvalue())


class KnownMistakes(unittest.TestCase):
    @unittest.expectedFailure
    def test_swapped_roles(self):
        self.assertNotEqual(first_verdict("We pay for return shipping."), "supported")

    @unittest.expectedFailure
    def test_dropped_condition(self):
        self.assertNotEqual(
            first_verdict("Orders ship free within the United States."), "supported"
        )

    @unittest.expectedFailure
    def test_words_reused_with_another_meaning(self):
        self.assertNotEqual(first_verdict("Damaged items can be returned."), "supported")


if __name__ == "__main__":
    unittest.main()

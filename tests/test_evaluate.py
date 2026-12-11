"""
Automatic checks for src/evaluate.py (roadmap step 8)

We test the measuring tool itself with fake brains whose score we know
in advance. If the ruler is wrong, every measurement is wrong.

Run from the project folder (with .venv active):
    python -m unittest discover tests -v
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import evaluate  # noqa: E402

TEST_SET = evaluate.DATA_SETS[1][1]


def answer_key_brain(rows):
    """A 'perfect' brain: it returns the answer key."""
    by_text = {row["text"]: row for row in rows}

    def brain(text, received_at):
        row = by_text[text]
        time = row["expected_time"]
        exact = time if ":" in time else None
        return {
            "intent": row["expected_intent"], "language": row["language"],
            "brand": row["expected_brand"] or None,
            "models": [m for m in row["expected_model"].split("; ") if m],
            "date": row["expected_date"] or None,
            "time": exact, "period": None if exact else (time or None),
            "name": row["expected_name"] or None, "phone": row["expected_phone"] or None,
        }
    return brain


def always_other(text, received_at):
    return {"intent": "other", "language": "en", "brand": None, "models": [], "date": None,
            "time": None, "period": None, "name": None, "phone": None}


class EvaluateTests(unittest.TestCase):

    def setUp(self):
        self.rows = evaluate.load_rows(TEST_SET)

    def test_test_set_is_complete(self):
        self.assertEqual(len(self.rows), 40)
        self.assertEqual({r["expected_intent"] for r in self.rows}, set(evaluate.INTENTS))

    def test_perfect_brain_scores_100_percent(self):
        scores = evaluate.evaluate(self.rows, answer_key_brain(self.rows))
        for field in evaluate.FIELDS:
            self.assertEqual(scores["accuracy"][field], 1.0, msg=field)
        self.assertEqual(evaluate.wrong_intents(scores), [])
        self.assertIn("PASS", evaluate.kpi_line(scores))

    def test_always_other_scores_share_of_other(self):
        """6 of 40 test messages are 'other' -> 15% intent accuracy, KPI fails."""
        scores = evaluate.evaluate(self.rows, always_other)
        self.assertAlmostEqual(scores["accuracy"]["intent"], 6 / 40)
        self.assertEqual(len(evaluate.wrong_intents(scores)), 34)
        self.assertIn("FAIL", evaluate.kpi_line(scores))

    def test_confusion_matrix_and_recall(self):
        scores = evaluate.evaluate(self.rows, always_other)
        self.assertEqual(scores["confusion"][("complaint", "other")], 7)
        self.assertEqual(evaluate.recall_per_intent(scores)["other"], (6, 6))
        self.assertEqual(evaluate.recall_per_intent(scores)["complaint"], (0, 7))

    def test_exactly_90_percent_is_not_enough(self):
        """The KPI says MORE than 90%."""
        scores = {"accuracy": {"intent": 0.90}, "correct": {"intent": 36}, "total": 40}
        self.assertIn("FAIL", evaluate.kpi_line(scores))

    def test_report_is_written(self):
        scores = evaluate.evaluate(self.rows, always_other)
        section = evaluate.markdown_section("Test set", TEST_SET, scores)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.md"
            evaluate.write_report(path, "fake brain", [section])
            text = path.read_text(encoding="utf-8")
        self.assertIn("Confusion matrix", text)
        self.assertIn("FAIL", text)


if __name__ == "__main__":
    unittest.main()

"""
Accuracy test (roadmap step 8, KPI: more than 90% correct intent)

Runs a brain over labeled messages and compares its answers with the
answer key (the expected_* columns).

Two data sets:
    data/messages.csv       TUNING set (30). The mock rules were written while
                            looking at these, so the score here is too optimistic.
    data/test_messages.csv  TEST set (40). Unseen messages, committed before the
                            first evaluation. ONLY this score counts for the KPI.

Run from the project folder (with .venv active):
    python src/evaluate.py                                  # both sets, mock brain
    python src/evaluate.py --report docs/accuracy-report.md # also save a report
    python src/evaluate.py --brain claude                   # needs an API key (costs money)
"""

import argparse
import csv
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import agent
import database
import mock_brain

INTENTS = ["sales_inquiry", "test_drive", "service_booking", "complaint", "other"]
FIELDS = ["intent", "brand", "model", "date", "time", "name", "phone"]
KPI_TARGET = 0.90  # business analysis, section 7

DATA_SETS = [
    ("Tuning set (rules were written on these)", database.DATA_FOLDER / "messages.csv"),
    ("Test set (unseen, counts for the KPI)", database.DATA_FOLDER / "test_messages.csv"),
]


# ============================================================
# Comparing one answer with the answer key
# ============================================================

def predicted(result, field):
    """The brain's answer for one field, written like the answer key."""
    if field == "model":
        return "; ".join(result["models"])
    if field == "time":
        return result["time"] or result["period"] or ""
    return result[field] or ""


def expected(row, field):
    return row[f"expected_{field}"].strip()


def load_rows(csv_path):
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def evaluate(rows, brain):
    """Run the brain on every row. Returns the scores and the details."""
    correct = Counter()
    confusion = Counter()  # (expected intent, predicted intent) -> how many
    details = []
    for row in rows:
        result = brain(row["text"], row["received_at"])
        fields = {}
        for field in FIELDS:
            want, got = expected(row, field), predicted(result, field)
            fields[field] = (want, got)
            if want == got:
                correct[field] += 1
        confusion[(expected(row, "intent"), result["intent"])] += 1
        details.append({"row": row, "fields": fields})
    total = len(rows)
    return {
        "total": total,
        "accuracy": {field: correct[field] / total for field in FIELDS},
        "correct": dict(correct),
        "confusion": confusion,
        "details": details,
    }


def wrong_intents(scores):
    return [d for d in scores["details"] if d["fields"]["intent"][0] != d["fields"]["intent"][1]]


def wrong_fields(scores):
    """Every field (except intent) that was wrong: (message id, field, expected, got)."""
    errors = []
    for d in scores["details"]:
        for field in FIELDS[1:]:
            want, got = d["fields"][field]
            if want != got:
                errors.append((d["row"]["message_id"], field, want, got))
    return errors


def recall_per_intent(scores):
    """For each intent: how many of its messages were recognised correctly."""
    result = {}
    for intent in INTENTS:
        total = sum(n for (want, _), n in scores["confusion"].items() if want == intent)
        hit = scores["confusion"][(intent, intent)]
        result[intent] = (hit, total)
    return result


# ============================================================
# Printing and the Markdown report
# ============================================================

def percent(value):
    return f"{value * 100:.0f}%"


def kpi_line(scores):
    accuracy = scores["accuracy"]["intent"]
    status = "PASS" if accuracy > KPI_TARGET else "FAIL"
    return (f"Intent accuracy {percent(accuracy)} "
            f"({scores['correct'].get('intent', 0)}/{scores['total']}) "
            f"- KPI > {percent(KPI_TARGET)}: {status}")


def print_summary(title, scores):
    print(f"\n=== {title} ===")
    print(kpi_line(scores))
    print("  " + "  ".join(f"{f}: {percent(scores['accuracy'][f])}" for f in FIELDS))
    for d in wrong_intents(scores):
        want, got = d["fields"]["intent"]
        print(f"  {d['row']['message_id']}: expected {want:<15} got {got:<15} {d['row']['text'][:60]}")


def markdown_section(title, csv_path, scores):
    lines = [f"## {title}", "",
             f"File: `{csv_path.relative_to(database.PROJECT_FOLDER).as_posix()}` "
             f"({scores['total']} messages)", "",
             f"**{kpi_line(scores)}**", "",
             "| Field | Correct | Accuracy |", "|---|---|---|"]
    for field in FIELDS:
        lines.append(f"| {field} | {scores['correct'].get(field, 0)}/{scores['total']} "
                     f"| {percent(scores['accuracy'][field])} |")

    lines += ["", "**Confusion matrix** (rows = correct intent, columns = brain's answer)", "",
              "| correct ↓ / predicted → | " + " | ".join(INTENTS) + " |",
              "|---|" + "---|" * len(INTENTS)]
    for want in INTENTS:
        cells = [str(scores["confusion"][(want, got)] or "·") for got in INTENTS]
        lines.append(f"| **{want}** | " + " | ".join(cells) + " |")

    lines += ["", "**Recognised per intent (recall)**", "", "| Intent | Recognised |", "|---|---|"]
    for intent, (hit, total) in recall_per_intent(scores).items():
        lines.append(f"| {intent} | {hit}/{total} |")

    errors = wrong_intents(scores)
    lines += ["", f"**Wrong intents ({len(errors)})**", ""]
    if errors:
        lines += ["| ID | Correct | Brain said | Message |", "|---|---|---|---|"]
        for d in errors:
            want, got = d["fields"]["intent"]
            text = d["row"]["text"].replace("|", "/")
            lines.append(f"| {d['row']['message_id']} | {want} | {got} | {text} |")
    else:
        lines.append("None.")

    field_errors = wrong_fields(scores)
    lines += ["", f"<details><summary>Other field errors ({len(field_errors)})</summary>", "",
              "| ID | Field | Correct | Brain said |", "|---|---|---|---|"]
    for message_id, field, want, got in field_errors:
        lines.append(f"| {message_id} | {field} | {want or '(empty)'} | {got or '(empty)'} |")
    lines += ["", "</details>", ""]
    return "\n".join(lines)


def write_report(path, brain_name, sections):
    header = [
        "# CarService Agent — Accuracy Report", "",
        f"**Brain:** {brain_name} · **Generated:** {date.today().isoformat()} · "
        "**Created by:** `python src/evaluate.py --report docs/accuracy-report.md`", "",
        "KPI from the business analysis: **more than 90% correct intent classification**.",
        "Only the **test set** counts: the mock brain's rules were written while looking at the",
        "tuning set, and the test set was committed to Git before the first evaluation.", "",
    ]
    Path(path).write_text("\n".join(header) + "\n".join(sections), encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Measure the brain's accuracy (step 8)")
    parser.add_argument("--brain", choices=["mock", "claude"], default="mock")
    parser.add_argument("--report", help="save a Markdown report to this file")
    args = parser.parse_args()

    if args.brain == "mock":
        brain, brain_name = mock_brain.analyze, "mock brain (rule-based)"
    else:
        import os
        os.environ["USE_MOCK"] = "false"
        brain, brain_name = agent.get_brain(), f"Claude ({__import__('claude_brain').MODEL})"

    sections = []
    for title, csv_path in DATA_SETS:
        scores = evaluate(load_rows(csv_path), brain)
        print_summary(title, scores)
        sections.append(markdown_section(title, csv_path, scores))

    if args.report:
        write_report(args.report, brain_name, sections)
        print(f"\nReport saved to {args.report}")


if __name__ == "__main__":
    main()

"""Write the final test report: the fine-tuned model against both untrained prompts.

    python -m scripts.evaluate_final

Reads the saved test scores and writes results/final/report.json. Needs the databases, no GPU.
"""

import argparse
from collections import defaultdict
from pathlib import Path

from scripts.compare_prompts import BASELINE, average
from scripts.compare_ranks import compare, correct_answers
from text2sql.db import run_query
from text2sql.files import ROOT, SPIDER, database_path, read_examples, write_json

FINAL = ROOT / "results" / "final"
# This test database shares a table with training databases. See docs/decisions.md, step 1.
SHARES_A_TABLE = "pets_1"


def accuracy(correct: dict[str, int], examples) -> dict:
    by_database = defaultdict(list)
    for example in examples:
        by_database[example.db_id].append(correct[example.id])
    total = sum(correct[example.id] for example in examples)
    return {"correct": total, **average(by_database)}


def report_on(models: dict[str, dict[str, int]], examples) -> dict:
    tuned = models["fine_tuned"]
    return {
        "questions": len(examples),
        "databases": len({example.db_id for example in examples}),
        "accuracy": {name: accuracy(correct, examples) for name, correct in models.items()},
        "gain_over_simple_prompt": compare(models["untrained_simple"], tuned, examples),
        "gain_over_strong_prompt": compare(models["untrained_strong"], tuned, examples),
    }


def main() -> dict:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spider", type=Path, default=SPIDER)
    parser.add_argument("--final", type=Path, default=FINAL)
    args = parser.parse_args()

    examples = read_examples("test")
    models = {
        "untrained_simple": correct_answers(BASELINE / "simple_test.scores.jsonl"),
        "untrained_strong": correct_answers(BASELINE / "strong_test.scores.jsonl"),
        "fine_tuned": correct_answers(args.final / "simple_test.scores.jsonl"),
    }
    # On these, a wrong query that also returns nothing counts as correct.
    empty = [
        e for e in examples if not run_query(database_path(args.spider, e.db_id), e.query).rows
    ]
    by_database = defaultdict(list)
    for example in examples:
        by_database[example.db_id].append(example)
    report = {
        "all_questions": report_on(models, examples),
        f"without_{SHARES_A_TABLE}": report_on(
            models, [e for e in examples if e.db_id != SHARES_A_TABLE]
        ),
        "questions_with_an_empty_answer": {
            "questions": len(empty),
            "correct": {name: sum(c[e.id] for e in empty) for name, c in models.items()},
        },
        "by_database": {
            db_id: {
                "questions": len(group),
                "correct": {name: sum(c[e.id] for e in group) for name, c in models.items()},
            }
            for db_id, group in sorted(by_database.items())
        },
    }
    write_json(args.final / "report.json", report)
    return report


if __name__ == "__main__":
    result = main()["all_questions"]
    print(f"Final test on {result['questions']} questions")
    for name, row in result["accuracy"].items():
        low, high = row["interval_95"]
        print(f"  {name:<18}{row['value']:.1%}  (95% interval {low:.1%} to {high:.1%})")

"""Compare the two baseline prompts question by question. Needs no GPU or databases.

    python -m scripts.compare_prompts

Writes results/baseline/comparison.json.
"""

from collections import defaultdict
from pathlib import Path

from text2sql.files import ROOT, read_examples, read_jsonl, write_json
from text2sql.score import CORRECT
from text2sql.stats import bootstrap_interval

BASELINE = ROOT / "results" / "baseline"


def average(values_by_database: dict[str, list[int]]) -> dict:
    values = [value for group in values_by_database.values() for value in group]
    low, high = bootstrap_interval(values_by_database)
    return {
        "value": round(sum(values) / len(values), 4),
        "interval_95": [round(low, 4), round(high, 4)],
    }


def compare(split: str, folder: Path = BASELINE) -> dict:
    correct = {
        prompt: {
            row["id"]: int(row["outcome"] == CORRECT)
            for row in read_jsonl(folder / f"{prompt}_{split}.scores.jsonl")
        }
        for prompt in ("simple", "strong")
    }
    simple, strong, difference = (defaultdict(list) for _ in range(3))
    for example in read_examples(split):
        before, after = correct["simple"][example.id], correct["strong"][example.id]
        simple[example.db_id].append(before)
        strong[example.db_id].append(after)
        difference[example.db_id].append(after - before)
    changes = [value for group in difference.values() for value in group]
    return {
        "questions": len(changes),
        "databases": len(difference),
        "simple_accuracy": average(simple),
        "strong_accuracy": average(strong),
        "strong_minus_simple": average(difference),
        "only_strong_correct": changes.count(1),
        "only_simple_correct": changes.count(-1),
    }


if __name__ == "__main__":
    result = {split: compare(split) for split in ("validation", "test")}
    write_json(BASELINE / "comparison.json", result)
    for name, row in result.items():
        print(name, row)

"""Compare every fine-tuned model with the untrained one on the validation set.

    python -m scripts.compare_ranks

Needs no GPU or databases. Writes results/finetuned/comparison.json.
"""

from collections import defaultdict
from pathlib import Path

from scripts.compare_prompts import BASELINE, average
from text2sql.files import ROOT, read_examples, read_jsonl, write_json
from text2sql.score import CORRECT

FINETUNED = ROOT / "results" / "finetuned"


def correct_answers(path: Path) -> dict[str, int]:
    return {row["id"]: int(row["outcome"] == CORRECT) for row in read_jsonl(path)}


def compare(before: dict[str, int], after: dict[str, int], examples) -> dict:
    difference = defaultdict(list)
    for example in examples:
        difference[example.db_id].append(after[example.id] - before[example.id])
    changes = [value for group in difference.values() for value in group]
    return {**average(difference), "fixed": changes.count(1), "broken": changes.count(-1)}


def main() -> dict:
    examples = read_examples("validation")
    untrained = {
        prompt: correct_answers(BASELINE / f"{prompt}_validation.scores.jsonl")
        for prompt in ("simple", "strong")
    }
    result = {}
    folders = sorted(FINETUNED.glob("rank*"), key=lambda path: int(path.name[4:]))
    for folder in folders:
        tuned = correct_answers(folder / "simple_validation.scores.jsonl")
        by_database = defaultdict(list)
        for example in examples:
            by_database[example.db_id].append(tuned[example.id])
        result[folder.name] = {
            "questions": len(examples),
            "accuracy": average(by_database),
            "gain_over_simple_prompt": compare(untrained["simple"], tuned, examples),
            "gain_over_strong_prompt": compare(untrained["strong"], tuned, examples),
        }
    write_json(FINETUNED / "comparison.json", result)
    return result


if __name__ == "__main__":
    for rank, row in main().items():
        print(rank, row)

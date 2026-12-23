"""Score saved answers by running them. Needs no GPU.

    python -m scripts.score_answers results/baseline/simple_validation.answers.jsonl

Writes <name>.scores.jsonl (one line per question) and <name>.summary.json next to the answers.
"""

import argparse
import json
import sqlite3
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

from text2sql.files import SPIDER, database_path, read_examples, read_jsonl, write_json, write_jsonl
from text2sql.score import CORRECT, OUTCOMES, Score, score_answer


def _score(job: tuple[Path, str, str]) -> Score:
    return score_answer(*job)


def score_file(answers_path: Path, spider: Path) -> dict:
    base = answers_path.name.removesuffix(".answers.jsonl")
    settings = json.loads(answers_path.with_name(f"{base}.settings.json").read_text("utf-8"))
    answers = {row["id"]: row for row in read_jsonl(answers_path)}
    examples = read_examples(settings["split"])[: settings["questions"]]
    missing = [example.id for example in examples if example.id not in answers]
    if missing or len(answers) != len(examples):
        raise SystemExit(
            f"{answers_path.name} has {len(answers)} of {len(examples)} answers."
            " Finish the run first: a score on part of the questions would be misleading."
        )

    jobs = [
        (database_path(spider, example.db_id), example.query, answers[example.id]["output"])
        for example in examples
    ]
    with ProcessPoolExecutor() as pool:
        scores = list(pool.map(_score, jobs, chunksize=8))

    write_jsonl(
        answers_path.with_name(f"{base}.scores.jsonl"),
        [{"id": example.id, **asdict(score)} for example, score in zip(examples, scores)],
    )
    counts = Counter(score.outcome for score in scores)
    summary = {
        "model": settings["model"],
        **({"adapter": settings["adapter"]} if "adapter" in settings else {}),
        "split": settings["split"],
        "prompt": settings["prompt"],
        "questions": len(examples),
        "correct": counts[CORRECT],
        "execution_accuracy": round(counts[CORRECT] / len(examples), 4),
        "outcomes": {name: counts[name] for name in OUTCOMES},
        "answers_cut_off": sum(row["cut_off"] for row in answers.values()),
        # Versions differ on a few invalid queries: some report an error, some run them.
        "sqlite_version": sqlite3.sqlite_version,
    }
    write_json(answers_path.with_name(f"{base}.summary.json"), summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answers", type=Path, nargs="+")
    parser.add_argument("--spider", type=Path, default=SPIDER)
    args = parser.parse_args()
    for path in args.answers:
        result = score_file(path, args.spider)
        print(
            f"{result['prompt']:<7}{result['split']:<11}"
            f"{result['correct']:>5} of {result['questions']} correct"
            f" ({result['execution_accuracy']:.1%})  {result['outcomes']}"
        )

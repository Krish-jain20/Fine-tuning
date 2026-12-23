"""Build data/ and results/data_report.json from the full Spider download.

    python -m scripts.prepare_data --spider raw/spider_data
"""

import argparse
import hashlib
import json
import sqlite3
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from text2sql.db import DEFAULT_TIMEOUT, read_schema, run_query
from text2sql.prepare import (
    COPY_THRESHOLD,
    SEED,
    Example,
    choose_validation_databases,
    count_by_database,
    find_duplicates,
    group_copies,
    profile,
    similar_pairs,
)

ROOT = Path(__file__).resolve().parent.parent


def load(path: Path, prefix: str) -> list[Example]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    return [
        Example(f"{prefix}-{i:05d}", row["db_id"], row["question"].strip(), row["query"].strip())
        for i, row in enumerate(rows)
    ]


def check(job: tuple[Path, str]) -> tuple[str | None, int]:
    """Return the error, if any, and how many rows came back."""
    result = run_query(*job, timeout=DEFAULT_TIMEOUT)
    return result.error, len(result.rows)


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = (json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    path.write_text("".join(lines), encoding="utf-8")


def prepare(spider: Path, out: Path) -> dict:
    train_all = load(spider / "train_spider.json", "train")
    test = load(spider / "dev.json", "dev")

    db_ids = sorted({example.db_id for example in train_all + test})
    paths = {name: spider / "database" / name / f"{name}.sqlite" for name in db_ids}
    missing = [name for name, path in paths.items() if not path.is_file()]
    if missing:
        raise SystemExit(f"Databases missing from the download: {', '.join(missing)}")

    # 1. Run every reference query.
    everything = train_all + test
    with ProcessPoolExecutor() as pool:
        jobs = [(paths[example.db_id], example.query) for example in everything]
        outcomes = dict(zip((e.id for e in everything), pool.map(check, jobs, chunksize=50)))

    # 2. Remove training examples that fail or repeat. Test examples always stay.
    log = []
    failed_test = []
    for example in everything:
        error, _ = outcomes[example.id]
        if error is None:
            continue
        if example.id.startswith("dev"):
            failed_test.append({**example.to_dict(), "error": error})
        else:
            log.append({**example.to_dict(), "reason": "query failed", "detail": error})
    failed_ids = {row["id"] for row in log}
    running = [example for example in train_all if example.id not in failed_ids]
    repeats = find_duplicates(running)
    log += [
        {**example.to_dict(), "reason": "duplicate", "detail": f"same as {repeats[example.id]}"}
        for example in running
        if example.id in repeats
    ]
    usable = [example for example in running if example.id not in repeats]

    # 3. Drop training databases that are copies of a test database.
    schemas = {name: read_schema(path) for name, path in paths.items()}
    test_dbs = {example.db_id for example in test}
    groups = group_copies(schemas)
    leaking = {name for group in groups if test_dbs & set(group) for name in group} - test_dbs
    log += [
        {**example.to_dict(), "reason": "copy of a test database", "detail": example.db_id}
        for example in usable
        if example.db_id in leaking
    ]
    usable = [example for example in usable if example.db_id not in leaking]

    # 4. Hold out whole databases for validation.
    available = {example.db_id for example in usable}
    train_groups = [kept for group in groups if (kept := [n for n in group if n in available])]
    validation_dbs = choose_validation_databases(train_groups)
    splits = {
        "train": [e for e in usable if e.db_id not in validation_dbs],
        "validation": [e for e in usable if e.db_id in validation_dbs],
        "test": test,
    }

    for name, examples in splits.items():
        write_jsonl(out / "data" / f"{name}.jsonl", [example.to_dict() for example in examples])
    write_jsonl(out / "data" / "removed.jsonl", sorted(log, key=lambda row: row["id"]))
    split_of = {e.db_id: name for name, examples in splits.items() for e in examples}
    write_json(
        out / "data" / "databases.json",
        {
            name: {
                "split": split_of.get(name, "removed"),
                "sha256": hashlib.sha256(paths[name].read_bytes()).hexdigest(),
                "schema": schemas[name],
            }
            for name in db_ids
        },
    )

    report = {
        "source": {"train_spider.json": len(train_all), "dev.json": len(test)},
        "settings": {
            "seed": SEED,
            "query_timeout_seconds": DEFAULT_TIMEOUT,
            "copy_threshold": COPY_THRESHOLD,
            "sqlite_version": sqlite3.sqlite_version,
        },
        "removed_from_training": {
            "total": len(log),
            "by_reason": dict(sorted(Counter(row["reason"] for row in log).items())),
        },
        "test_queries_that_fail": failed_test,
        "splits": {
            name: {
                **profile(examples),
                "queries_returning_no_rows": sum(
                    outcomes[e.id][0] is None and outcomes[e.id][1] == 0 for e in examples
                ),
                "questions_per_database": count_by_database(examples),
            }
            for name, examples in splits.items()
        },
        "similar_database_pairs": [
            {"databases": [a, b], "similarity": round(score, 3)}
            for a, b, score in similar_pairs(schemas)
        ],
    }
    write_json(out / "results" / "data_report.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spider", type=Path, required=True, help="unpacked spider_data folder")
    parser.add_argument("--out", type=Path, default=ROOT)
    args = parser.parse_args()
    summary = prepare(args.spider, args.out)
    for name, split in summary["splits"].items():
        print(f"{name:<11}{split['examples']:>6} questions on {split['databases']:>3} databases")
    print("Removed from training:", summary["removed_from_training"])
    print("Test queries that fail:", len(summary["test_queries_that_fail"]))

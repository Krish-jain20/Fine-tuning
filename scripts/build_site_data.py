"""Collect everything the website shows from the saved results.

    python -m scripts.build_site_data

Writes site/data/results.json and one site/data/runs/<database>.json per demo database. Needs the
databases, no GPU. Nothing is scored again: each saved query is run once more to get the rows it
returns, and the script stops if any outcome differs from the saved score.
"""

import argparse
import json
import re
import sqlite3
from pathlib import Path

from text2sql.db import connect_read_only, run_query
from text2sql.files import ROOT, SPIDER, database_path, read_examples, read_jsonl, write_text
from text2sql.score import CORRECT, SQL_ERROR, has_outer_order, same_result

SITE_DATA = ROOT / "site" / "data"
RESULTS = ROOT / "results"
SCORES = {
    "base": RESULTS / "baseline" / "simple_test.scores.jsonl",
    "tuned": RESULTS / "final" / "simple_test.scores.jsonl",
}

# Test databases with a subject anyone understands and few tables. All their questions are shown.
DATABASES = {
    "concert_singer": {
        "title": "Concerts",
        "about": "Singers, stadiums and the concerts between them",
        # Every list includes one question that the fine-tuned model gets wrong.
        "suggested": ["dev-00037", "dev-00041", "dev-00043"],
    },
    "tvshow": {
        "title": "TV channels",
        "about": "Channels, and the series and cartoons they show",
        "suggested": ["dev-00634", "dev-00638", "dev-00632"],
    },
    "world_1": {
        "title": "World",
        "about": "Countries, cities and languages",
        "suggested": ["dev-00790", "dev-00740", "dev-00719"],
    },
}
ROWS_SHOWN = 5
# The head to head plays every 19th recorded question, so that nobody picks the good ones.
HEAD_TO_HEAD_EVERY = 19
ROWS_READ = 100_000

_NAME = r"(?:\"[^\"]+\"|`[^`]+`|\w+)"
_SOURCE = re.compile(rf"\b(?:from|join)\s+({_NAME})(?:\s+(?:as\s+)?({_NAME}))?", re.IGNORECASE)
_WORD = re.compile(rf"'(?:[^']|'')*'|(?:({_NAME})\s*\.\s*)?({_NAME})")
_EQUAL = re.compile(rf"({_NAME})\s*\.\s*({_NAME})\s*=\s*({_NAME})\s*\.\s*({_NAME})")
_NOT_AN_ALIAS = {
    "as", "cross", "except", "group", "having", "inner", "intersect", "join", "left", "limit",
    "natural", "on", "order", "outer", "union", "where",
}  # fmt: skip


def describe_tables(path: Path) -> list[dict]:
    connection = connect_read_only(path)
    try:
        names = connection.execute(
            "SELECT name FROM sqlite_master"
            " WHERE type = 'table' AND name NOT LIKE 'sqlite\\_%' ESCAPE '\\' ORDER BY rowid"
        ).fetchall()
        tables = []
        for (name,) in names:
            links = {
                source: target
                for target, source in connection.execute(
                    'SELECT "table", "from" FROM pragma_foreign_key_list(?)', (name,)
                )
            }
            quoted = name.replace('"', '""')
            tables.append(
                {
                    "name": name,
                    "rows": connection.execute(f'SELECT count(*) FROM "{quoted}"').fetchone()[0],
                    "columns": [
                        {
                            "name": column,
                            "type": kind.lower(),
                            "key": bool(key),
                            "link": links.get(column),
                        }
                        for column, kind, key in connection.execute(
                            "SELECT name, type, pk FROM pragma_table_info(?) ORDER BY cid", (name,)
                        )
                    ],
                }
            )
        return tables
    finally:
        connection.close()


def columns_read(path: Path, sql: str, tables: list[dict]) -> dict[str, list[str]]:
    """Ask SQLite which tables and columns a valid query reads."""
    known = {table["name"]: [c["name"] for c in table["columns"]] for table in tables}
    seen: dict[str, set[str]] = {}

    def note(action, table, column, *_):
        if action == sqlite3.SQLITE_READ and table in known:
            seen.setdefault(table, set()).add(column)
        return sqlite3.SQLITE_OK

    connection = connect_read_only(path)
    try:
        connection.set_authorizer(note)
        connection.execute(f"EXPLAIN {sql}").fetchall()
    finally:
        connection.close()
    return _in_schema_order(seen, known)


def columns_named(sql: str, tables: list[dict]) -> dict[str, list[str]]:
    """For a query SQLite rejects, find the real tables and columns that its text names."""
    known = {table["name"]: [c["name"] for c in table["columns"]] for table in tables}
    sources = _sources(sql, known)
    seen: dict[str, set[str]] = {table: set() for table in sources.values()}
    for match in _WORD.finditer(sql):
        if not match[2]:
            continue
        owner, column = match[1], _plain(match[2])
        owners = [sources.get(_plain(owner))] if owner else set(sources.values())
        for table in owners:
            seen.setdefault(table, set()).update(
                name for name in known.get(table, []) if name.lower() == column
            )
    return _in_schema_order(seen, known)


def missing_column(sql: str, error: str, tables: list[dict]) -> dict | None:
    """Say which table the model expected to hold a column that isn't there."""
    match = re.fullmatch(r"no such column: (?:(\w+)\.)?(\w+)", error)
    if not match:
        return None
    sources = _sources(sql, {table["name"]: [] for table in tables})
    if match[1]:
        table = sources.get(match[1].lower())
    else:
        used = set(sources.values())
        table = used.pop() if len(used) == 1 else None
    return {"table": table, "column": match[2]}


def joined_columns(sql: str, tables: list[dict]) -> list[list[str]]:
    """List the column pairs a query sets equal across two tables: [table, column, table, column]."""
    known = {t["name"]: {c["name"].lower(): c["name"] for c in t["columns"]} for t in tables}
    sources = _sources(sql, {name: [] for name in known})
    pairs = []
    for match in _EQUAL.finditer(sql):
        left, right = sources.get(_plain(match[1])), sources.get(_plain(match[3]))
        if not left or not right or left == right:
            continue
        a, b = known[left].get(_plain(match[2])), known[right].get(_plain(match[4]))
        if a and b and [left, a, right, b] not in pairs:
            pairs.append([left, a, right, b])
    return pairs


def _plain(name: str) -> str:
    return name.strip('"`').lower()


def _sources(sql: str, known: dict[str, list[str]]) -> dict[str, str]:
    """Map each table name and alias in the query to the real table."""
    real = {name.lower(): name for name in known}
    found = {}
    for table, alias in _SOURCE.findall(sql):
        if name := real.get(_plain(table)):
            found[_plain(table)] = name
            if alias and _plain(alias) not in _NOT_AN_ALIAS:
                found[_plain(alias)] = name
    return found


def _in_schema_order(seen: dict, known: dict[str, list[str]]) -> dict[str, list[str]]:
    return {
        table: [name for name in columns if name in seen[table]]
        for table, columns in known.items()
        if table in seen
    }


def run_for_display(path: Path, sql: str) -> dict:
    connection = connect_read_only(path)
    try:
        cursor = connection.execute(sql)
        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchmany(ROWS_READ + 1)
    finally:
        connection.close()
    if len(rows) > ROWS_READ:
        raise SystemExit(f"More than {ROWS_READ} rows, so the count would be wrong: {sql}")
    return {"columns": columns, "rows": rows[:ROWS_SHOWN], "total": len(rows)}


def recorded_answer(path: Path, score: dict, reference: str, tables: list[dict]) -> dict:
    """One model's saved answer, with the rows it returns or the error it causes."""
    sql, outcome = score["sql"], score["outcome"]
    answer = {"sql": sql, "outcome": outcome}
    if sql is None:
        return answer
    result = run_query(path, sql)
    if outcome == SQL_ERROR:
        if result.error != score["error"]:
            raise SystemExit(f"{score['id']} now gives {result.error}, not {score['error']}")
        return answer | {
            "error": result.error,
            "missing": missing_column(sql, result.error, tables),
            "uses": columns_named(sql, tables),
            "joins": joined_columns(sql, tables),
        }
    if not result.ok:
        raise SystemExit(f"{score['id']} now fails: {result.error}")
    expected = run_query(path, reference).rows
    if same_result(expected, result.rows, has_outer_order(reference)) != (outcome == CORRECT):
        raise SystemExit(f"{score['id']} no longer scores {outcome}")
    return answer | {
        "result": run_for_display(path, sql),
        "uses": columns_read(path, sql, tables),
        "joins": joined_columns(sql, tables),
    }


def build_runs(db_id: str, spider: Path, examples, scores: dict[str, dict]) -> dict:
    path = database_path(spider, db_id)
    tables = describe_tables(path)
    return {
        "id": db_id,
        "tables": tables,
        "questions": [
            {
                "id": example.id,
                "question": " ".join(example.question.split()),
                "base": recorded_answer(path, scores["base"][example.id], example.query, tables),
                "tuned": recorded_answer(path, scores["tuned"][example.id], example.query, tables),
                "reference": {
                    "sql": " ".join(example.query.split()),
                    "result": run_for_display(path, example.query),
                },
            }
            for example in examples
        ],
    }


def build_results() -> dict:
    """Copy the numbers the page shows. Percentages are worked out on the page, from the counts."""

    def load(name: str) -> dict:
        return json.loads((RESULTS / name).read_text("utf-8"))

    report = load("final/report.json")
    data = load("data_report.json")
    training = load("finetuned/rank16/training.json")
    failures = load("final/failures.json")
    return {
        "test": {
            key: report["all_questions"][key]
            for key in (
                "questions", "databases", "accuracy", "gain_over_simple_prompt",
                "gain_over_strong_prompt",
            )
        },
        "outcomes": {
            "untrained_simple": load("baseline/simple_test.summary.json")["outcomes"],
            "untrained_strong": load("baseline/strong_test.summary.json")["outcomes"],
            "fine_tuned": load("final/simple_test.summary.json")["outcomes"],
        },
        "data": {
            "removed": data["removed_from_training"]["total"],
            "splits": {
                name: {"examples": split["examples"], "databases": split["databases"]}
                for name, split in data["splits"].items()
            },
        },
        "training": {
            key: training[key]
            for key in (
                "rank", "epochs", "learning_rate", "steps", "trainable_parameters", "gpu",
                "minutes_since_last_start", "peak_gpu_memory_gb", "training_loss",
                "validation_loss",
            )
        },
        "failures": {"total": failures["failures"], "groups": failures["groups"]},
        "demo": [
            {"id": db_id, **about, **report["by_database"][db_id]}
            for db_id, about in DATABASES.items()
        ],
    }  # fmt: skip


def build_outcomes(examples, scores: dict[str, dict]) -> list[list]:
    """Every test question as [question, database, untrained right, fine-tuned right]."""
    return [
        [
            " ".join(example.question.split()),
            example.db_id,
            *(int(scores[name][example.id]["outcome"] == CORRECT) for name in ("base", "tuned")),
        ]
        for example in examples
    ]


def build_head_to_head(examples, scores: dict[str, dict]) -> dict:
    """A fixed sample of the recorded questions, with only what the head to head shows."""
    recorded = [e for db_id in DATABASES for e in examples if e.db_id == db_id]
    return {
        "every": HEAD_TO_HEAD_EVERY,
        "recorded": len(recorded),
        "questions": [
            {
                "id": example.id,
                "question": " ".join(example.question.split()),
                **{
                    name: {key: scores[name][example.id][key] for key in ("sql", "outcome", "error")}
                    for name in ("base", "tuned")
                },
            }
            for example in recorded[::HEAD_TO_HEAD_EVERY]
        ],
    }


def write_compact(path: Path, value: object) -> None:
    write_text(path, json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spider", type=Path, default=SPIDER)
    spider = parser.parse_args().spider

    scores = {name: {row["id"]: row for row in read_jsonl(p)} for name, p in SCORES.items()}
    examples = read_examples("test")
    write_text(
        SITE_DATA / "results.json",
        json.dumps(build_results(), indent=2, ensure_ascii=False) + "\n",
    )
    write_compact(SITE_DATA / "outcomes.json", build_outcomes(examples, scores))
    write_compact(SITE_DATA / "head_to_head.json", build_head_to_head(examples, scores))
    for db_id in DATABASES:
        runs = build_runs(db_id, spider, [e for e in examples if e.db_id == db_id], scores)
        write_compact(SITE_DATA / "runs" / f"{db_id}.json", runs)
        print(f"{db_id}: {len(runs['questions'])} recorded questions")


if __name__ == "__main__":
    main()

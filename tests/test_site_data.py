"""The website must show the saved results, and nothing else."""

import json

import pytest

from scripts.build_site_data import (
    DATABASES, SCORES, SITE_DATA, build_results, build_head_to_head, build_outcomes,
    columns_named, joined_columns, missing_column,
)  # fmt: skip
from text2sql.files import read_examples, read_jsonl

TABLES = [
    {"name": "Singer", "columns": [{"name": "Singer_ID"}, {"name": "Name"}, {"name": "Age"}]},
    {"name": "Concert", "columns": [{"name": "Singer_ID"}, {"name": "Year"}]},
]


def test_site_numbers_match_the_results_files():
    assert json.loads((SITE_DATA / "results.json").read_text("utf-8")) == build_results()


def test_every_square_of_the_grid_is_a_real_test_question():
    scores = {name: {row["id"]: row for row in read_jsonl(p)} for name, p in SCORES.items()}
    shown = json.loads((SITE_DATA / "outcomes.json").read_text("utf-8"))
    assert shown == build_outcomes(read_examples("test"), scores)
    accuracy = build_results()["test"]["accuracy"]
    assert sum(row[2] for row in shown) == accuracy["untrained_simple"]["correct"]
    assert sum(row[3] for row in shown) == accuracy["fine_tuned"]["correct"]


def test_the_head_to_head_is_the_fixed_sample_of_saved_answers():
    scores = {name: {row["id"]: row for row in read_jsonl(p)} for name, p in SCORES.items()}
    shown = json.loads((SITE_DATA / "head_to_head.json").read_text("utf-8"))
    assert shown == build_head_to_head(read_examples("test"), scores)


@pytest.mark.parametrize("db_id", DATABASES)
def test_recorded_runs_are_the_saved_answers_to_every_question(db_id):
    runs = json.loads((SITE_DATA / "runs" / f"{db_id}.json").read_text("utf-8"))
    examples = {e.id: e for e in read_examples("test") if e.db_id == db_id}
    assert [q["id"] for q in runs["questions"]] == list(examples)
    assert set(DATABASES[db_id]["suggested"]) <= set(examples)
    for name, path in SCORES.items():
        scores = {row["id"]: row for row in read_jsonl(path)}
        for question in runs["questions"]:
            saved, shown = scores[question["id"]], question[name]
            assert (shown["sql"], shown["outcome"]) == (saved["sql"], saved["outcome"])
            assert shown.get("error") == saved["error"]


def test_every_suggestion_list_shows_a_fine_tuned_failure():
    scores = {row["id"]: row["outcome"] for row in read_jsonl(SCORES["tuned"])}
    for database in DATABASES.values():
        assert any(scores[question] != "correct" for question in database["suggested"])


def test_a_rejected_query_still_shows_the_columns_it_names():
    sql = "SELECT T2.Name FROM singer AS T1 JOIN concert AS T2 ON T1.singer_id = T2.singer_id WHERE T1.Age > 3"
    assert columns_named(sql, TABLES) == {"Singer": ["Singer_ID", "Age"], "Concert": ["Singer_ID"]}
    assert missing_column(sql, "no such column: T2.Name", TABLES) == {
        "table": "Concert",
        "column": "Name",
    }


def test_joins_are_the_columns_a_query_sets_equal():
    sql = "SELECT T1.Name FROM singer AS T1 JOIN concert AS T2 ON T1.singer_id = T2.Singer_ID WHERE T1.Age = T1.Age"
    assert joined_columns(sql, TABLES) == [["Singer", "Singer_ID", "Concert", "Singer_ID"]]


def test_a_missing_column_has_no_table_when_that_is_unclear():
    sql = "SELECT city FROM singer WHERE singer_id IN (SELECT singer_id FROM concert)"
    assert missing_column(sql, "no such column: city", TABLES) == {"table": None, "column": "city"}

import json
import sqlite3

import pytest

from scripts.prepare_data import prepare
from text2sql.prepare import (
    Example,
    choose_validation_databases,
    find_duplicates,
    group_copies,
    schema_similarity,
)


def example(id, question="How many?", query="SELECT 1", db_id="a"):
    return Example(id, db_id, question, query)


def test_repeats_ignore_question_case_and_spacing():
    rows = [example("1"), example("2", question="how  MANY?"), example("3", query="SELECT  1")]
    assert find_duplicates(rows) == {"2": "1", "3": "1"}


def test_different_text_values_are_not_repeats():
    rows = [example("1", query="SELECT 'USA'"), example("2", query="SELECT 'usa'")]
    assert find_duplicates(rows) == {}


def test_same_question_on_another_database_is_not_a_repeat():
    assert find_duplicates([example("1"), example("2", db_id="b")]) == {}


def test_similarity_sees_through_naming_style():
    # chinook_1 and store_1 are the same music shop written in two styles.
    assert schema_similarity({"Album": ["ArtistId"]}, {"albums": ["artist_id"]}) == 1.0
    assert schema_similarity({"t": ["a", "b"]}, {"t": ["a", "c"]}) == pytest.approx(1 / 3)


def test_copies_are_grouped_through_a_chain():
    schemas = {
        "one": {"t": ["a", "b", "c"]},
        "two": {"t": ["b", "c", "d"]},
        "three": {"t": ["c", "d", "e"]},
        "other": {"x": ["y"]},
    }
    assert group_copies(schemas, threshold=0.5) == [["one", "three", "two"], ["other"]]


def test_validation_choice_is_repeatable_and_keeps_groups_whole():
    groups = [[f"db{i}"] for i in range(18)] + [["copy1", "copy2"]]
    for seed in range(50):
        chosen = choose_validation_databases(groups, share=0.2, seed=seed)
        assert chosen == choose_validation_databases(groups[::-1], share=0.2, seed=seed)
        assert len(chosen) == 4
        assert ("copy1" in chosen) == ("copy2" in chosen)


@pytest.fixture
def spider(tmp_path):
    """A tiny Spider: 20 training databases, one of them a renamed copy of the test one."""
    folder = tmp_path / "spider"
    train = []

    def add_database(name, table):
        path = folder / "database" / name / f"{name}.sqlite"
        path.parent.mkdir(parents=True)
        connection = sqlite3.connect(path)
        connection.execute(f"CREATE TABLE {table} (id INTEGER, label TEXT)")
        connection.execute(f"INSERT INTO {table} VALUES (1, 'x')")
        connection.commit()
        connection.close()

    def row(db_id, question, query):
        return {"db_id": db_id, "question": question, "query": query}

    for i in range(19):
        add_database(f"db{i}", f"t{i}")
        train.append(row(f"db{i}", "How many?", f"SELECT count(*) FROM t{i}"))
    add_database("held_out", "secret")
    add_database("held_out_copy", "Secret")
    train.append(row("held_out_copy", "Labels?", "SELECT label FROM secret"))
    train.append(row("db0", "how many?", "SELECT count(*) FROM t0"))
    train.append(row("db1", "Broken?", "SELECT nothing FROM t1"))
    test = [
        row("held_out", "Labels?", "SELECT label FROM secret"),
        row("held_out", "Broken?", "SELECT nothing FROM secret"),
        row("held_out", "None?", "SELECT label FROM secret WHERE id = 9"),
    ]
    (folder / "train_spider.json").write_text(json.dumps(train))
    (folder / "dev.json").write_text(json.dumps(test))
    return folder


def test_full_run(spider, tmp_path):
    report = prepare(spider, tmp_path / "out")
    data = tmp_path / "out" / "data"
    splits = {
        name: [json.loads(line) for line in (data / f"{name}.jsonl").read_text().splitlines()]
        for name in ("train", "validation", "test", "removed")
    }

    assert {(r["db_id"], r["reason"]) for r in splits["removed"]} == {
        ("db0", "duplicate"),
        ("db1", "query failed"),
        ("held_out_copy", "copy of a test database"),
    }
    assert len(splits["train"]) + len(splits["validation"]) == 19
    assert len(splits["validation"]) == 2

    # A failing test query is reported, but the question stays in the test set.
    assert len(splits["test"]) == 3
    assert [r["question"] for r in report["test_queries_that_fail"]] == ["Broken?"]
    assert report["splits"]["test"]["queries_returning_no_rows"] == 1


def test_missing_database_stops_the_run(spider, tmp_path):
    (spider / "database" / "db3" / "db3.sqlite").unlink()
    with pytest.raises(SystemExit, match="db3"):
        prepare(spider, tmp_path / "out")

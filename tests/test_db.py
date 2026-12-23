import sqlite3

import pytest

from text2sql.db import read_schema, run_query


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "people.sqlite"
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE Person (Name TEXT, Age INTEGER)")
    connection.executemany("INSERT INTO Person VALUES (?, ?)", [("Ann", 30), ("Dan", 40)])
    connection.commit()
    connection.close()
    return path


def test_returns_rows(database):
    assert run_query(database, "SELECT name FROM person WHERE age > 35").rows == [("Dan",)]


def test_double_quoted_text_works(database):
    # Many Spider queries write text in double quotes. Some SQLite builds reject that.
    assert run_query(database, 'SELECT age FROM person WHERE name = "Dan"').rows == [(40,)]


def test_bad_query_reports_the_error(database):
    result = run_query(database, "SELECT salary FROM person")
    assert not result.ok
    assert "salary" in result.error


def test_slow_query_is_stopped(database):
    endless = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT max(i) FROM n"
    result = run_query(database, endless, timeout=0.2)
    assert result.timed_out
    assert not result.ok


@pytest.mark.parametrize("sql", ["DELETE FROM person", "DROP TABLE person"])
def test_database_cannot_be_changed(database, sql):
    assert not run_query(database, sql).ok
    assert run_query(database, "SELECT count(*) FROM person").rows == [(2,)]


def test_missing_database_is_not_created(tmp_path):
    path = tmp_path / "missing.sqlite"
    assert not run_query(path, "SELECT 1").ok
    assert not path.exists()


def test_text_that_is_not_utf8_can_be_read(database):
    result = run_query(database, "SELECT CAST(x'4AFF' AS TEXT)")
    assert result.rows == [("J\ufffd",)]


def test_read_schema(database):
    assert read_schema(database) == {"Person": ["Name", "Age"]}

import sqlite3

import pytest

from text2sql.score import (
    CORRECT,
    NO_SQL,
    SQL_ERROR,
    TIMED_OUT,
    WRONG_RESULT,
    extract_sql,
    has_outer_order,
    same_result,
    score_answer,
)


@pytest.mark.parametrize(
    "output, sql",
    [
        ("SELECT 1", "SELECT 1"),
        ("select 1;", "select 1"),
        ("```sql\nSELECT a\nFROM t;\n```\nThis query selects a.", "SELECT a\nFROM t"),
        ("Here is the query:\n```\nSELECT 1\n```", "SELECT 1"),
        ("```sqlite\nSELECT 1", "SELECT 1"),  # cut off before the closing fence
        ("Here you go:\nSELECT 1\n\nIt returns one.", "SELECT 1"),
        ("SELECT 1; SELECT 2", "SELECT 1"),
        ("SELECT 'a;b' FROM t; DROP TABLE t", "SELECT 'a;b' FROM t"),
        ("WITH x AS (SELECT 1) SELECT * FROM x", "WITH x AS (SELECT 1) SELECT * FROM x"),
        ("```sql\nDROP TABLE t\n```", None),
        ("ATTACH DATABASE 'new.db' AS x", None),
        ("I don't know.", None),
        ("", None),
    ],
)
def test_extract_sql(output, sql):
    assert extract_sql(output) == sql


@pytest.mark.parametrize(
    "sql, ordered",
    [
        ("SELECT a FROM t ORDER BY a", True),
        ("SELECT a FROM t order  by (a)", True),
        ("SELECT a FROM t WHERE b = (SELECT b FROM u ORDER BY b LIMIT 1)", False),
        ("SELECT a FROM t WHERE b = 'order by'", False),
        ("SELECT a FROM t WHERE b = ')' ORDER BY a", True),
    ],
)
def test_has_outer_order(sql, ordered):
    assert has_outer_order(sql) is ordered


def test_row_order_matters_only_when_asked():
    a, b = [(1,), (2,)], [(2,), (1,)]
    assert same_result(a, b, ordered=False)
    assert not same_result(a, b, ordered=True)
    assert same_result(a, a, ordered=True)


@pytest.mark.parametrize("ordered", [True, False])
def test_column_order_does_not_matter(ordered):
    assert same_result([("a", 1), ("b", 2)], [(1, "a"), (2, "b")], ordered)


@pytest.mark.parametrize("ordered", [True, False])
def test_same_values_paired_differently_are_wrong(ordered):
    assert not same_result([(1, 1), (2, 2)], [(1, 2), (2, 1)], ordered)


def test_repeated_rows_count():
    assert not same_result([(1,), (1,), (2,)], [(1,), (2,), (2,)], ordered=False)
    assert not same_result([(1,)], [(1,), (1,)], ordered=False)


def test_extra_columns_are_wrong():
    assert not same_result([(1,)], [(1, 2)], ordered=False)


def test_number_types_and_rounding_noise_are_ignored():
    assert same_result([(2, 0.3)], [(2.0, 0.1 + 0.2)], ordered=False)
    assert not same_result([(0.3,)], [(0.31,)], ordered=False)
    assert not same_result([(1,)], [("1",)], ordered=False)


def test_many_equal_columns_are_fast():
    rows = [tuple([i % 2] * 12) for i in range(50)]
    assert same_result(rows, rows, ordered=False)


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "shop.sqlite"
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE item (name TEXT, price REAL)")
    connection.executemany("INSERT INTO item VALUES (?, ?)", [("pen", 1), ("cup", 5), ("hat", 9)])
    connection.commit()
    connection.close()
    return path


@pytest.mark.parametrize(
    "output, outcome",
    [
        ("```sql\nSELECT i.name FROM item i WHERE i.price >= 5\n```", CORRECT),
        ("SELECT name FROM item", WRONG_RESULT),
        ("SELECT title FROM item", SQL_ERROR),
        ("No idea.", NO_SQL),
        ("WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT max(i) FROM n",
         TIMED_OUT),
        # Millions of rows, but reading stops as soon as there are too many.
        ("SELECT a.name FROM item a, item b, item c, item d, item e, item f, item g, item h,"
         " item i, item j, item k, item l, item m, item n, item o, item p, item q", WRONG_RESULT),
    ],
)  # fmt: skip
def test_score_answer(database, output, outcome):
    score = score_answer(database, "SELECT name FROM item WHERE price > 2", output, timeout=1)
    assert score.outcome == outcome


def test_two_empty_results_match(database):
    score = score_answer(
        database, "SELECT name FROM item WHERE price > 99", "SELECT price FROM item WHERE 0"
    )
    assert score.outcome == CORRECT


def test_broken_reference_query_stops_the_run(database):
    with pytest.raises(ValueError, match="reference query"):
        score_answer(database, "SELECT nothing FROM item", "SELECT 1")

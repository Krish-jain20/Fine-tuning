"""Execution accuracy: does the model's SQL return the same result as the reference SQL?"""

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from text2sql.db import DEFAULT_TIMEOUT, run_query

CORRECT = "correct"
WRONG_RESULT = "wrong_result"
SQL_ERROR = "sql_error"
TIMED_OUT = "timed_out"
NO_SQL = "no_sql"
OUTCOMES = (CORRECT, WRONG_RESULT, SQL_ERROR, TIMED_OUT, NO_SQL)

_FENCE = re.compile(r"```[ \t]*(?:sqlite|sql)?[ \t]*\n?(.*?)(?:```|\Z)", re.IGNORECASE | re.DOTALL)
_START = re.compile(r"^[ \t]*(?:select|with)\b", re.IGNORECASE | re.MULTILINE)
# Text in quotes, or one other character.
_TOKEN = re.compile(r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|`[^`]*`|\[[^\]]*\]|.", re.DOTALL)


@dataclass(frozen=True)
class Score:
    outcome: str
    sql: str | None
    error: str | None = None


def first_statement(text: str) -> str:
    """Cut at the first semicolon that is not inside quotes."""
    kept = []
    for match in _TOKEN.finditer(text):
        if match[0] == ";":
            break
        kept.append(match[0])
    return "".join(kept).strip()


def extract_sql(output: str) -> str | None:
    """Find the first SELECT or WITH query in a model's answer. Every model uses these rules."""
    for block in [*_FENCE.findall(output), output]:
        if start := _START.search(block):
            query = block[start.start() :]
            # Outside a code block, a blank line separates the query from an explanation.
            if block is output:
                query = re.split(r"\n\s*\n|\n```", query, maxsplit=1)[0]
            return first_statement(query)
    return None


def has_outer_order(sql: str) -> bool:
    """True if the final result is ordered. ORDER BY inside brackets does not count."""
    depth = 0
    outside = []
    for match in _TOKEN.finditer(sql):
        token = match[0]
        if token == ")":
            depth -= 1
        # Leave a space for quoted text, so that a value containing "order by" is ignored.
        outside.append(token if depth == 0 and len(token) == 1 else " ")
        if token == "(":
            depth += 1
    return bool(re.search(r"\border\s+by\b", "".join(outside), re.IGNORECASE))


def _clean(value: object) -> object:
    """Hide rounding noise: the order of a sum can change the last digits of a decimal."""
    return round(value, 6) if isinstance(value, float) else value


def same_result(expected: list[tuple], actual: list[tuple], ordered: bool) -> bool:
    """Compare two results. Column order never matters, and row order only if `ordered`."""
    if len(expected) != len(actual):
        return False
    if not expected:
        return True
    if len(expected[0]) != len(actual[0]):
        return False

    left = list(zip(*[[_clean(v) for v in row] for row in expected]))
    right = list(zip(*[[_clean(v) for v in row] for row in actual]))
    if ordered:
        return Counter(left) == Counter(right)
    # Pair up the columns one at a time, and give up as soon as the rows built so far differ.
    if Counter(frozenset(Counter(c).items()) for c in left) != Counter(
        frozenset(Counter(c).items()) for c in right
    ):
        return False

    def pair(position: int, unused: list[int], chosen: list[int]) -> bool:
        if position == len(left):
            return True
        wanted = Counter(zip(*left[: position + 1]))
        tried = set()
        for index in unused:
            if right[index] in tried:
                continue
            tried.add(right[index])
            columns = [*chosen, index]
            if Counter(zip(*(right[i] for i in columns))) == wanted and pair(
                position + 1, [i for i in unused if i != index], columns
            ):
                return True
        return False

    return pair(0, list(range(len(right))), [])


def score_answer(
    path: Path, reference: str, output: str, timeout: float = DEFAULT_TIMEOUT
) -> Score:
    """Score one model answer against the reference query on the real database."""
    expected = run_query(path, reference, timeout)
    if not expected.ok:
        raise ValueError(f"The reference query failed on {path}: {expected.error}")
    sql = extract_sql(output)
    if sql is None:
        return Score(NO_SQL, None)
    # One extra row is enough to see that a result is too long.
    actual = run_query(path, sql, timeout, max_rows=len(expected.rows) + 1)
    if actual.timed_out:
        return Score(TIMED_OUT, sql, actual.error)
    if not actual.ok:
        return Score(SQL_ERROR, sql, actual.error)
    matches = same_result(expected.rows, actual.rows, has_outer_order(reference))
    return Score(CORRECT if matches else WRONG_RESULT, sql)

"""Read-only access to the Spider SQLite databases."""

import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_TIMEOUT = 30.0
# How many SQLite instructions run between two checks of the clock.
_CHECK_EVERY = 10_000


@dataclass
class QueryResult:
    rows: list[tuple] = field(default_factory=list)
    error: str | None = None
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.error is None


def connect_read_only(path: Path) -> sqlite3.Connection:
    """Open a database so that no query can change it, or create it by accident."""
    connection = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    # Some Spider databases contain text that is not valid UTF-8.
    connection.text_factory = lambda raw: raw.decode("utf-8", errors="replace")
    return connection


def run_query(
    path: Path, sql: str, timeout: float = DEFAULT_TIMEOUT, max_rows: int | None = None
) -> QueryResult:
    """Run one query and report an error instead of raising it.

    With max_rows, stop reading there: a bad join can return millions of rows.
    """
    try:
        connection = connect_read_only(path)
    except sqlite3.Error as error:
        return QueryResult(error=str(error))

    timed_out = False
    deadline = time.monotonic() + timeout

    def stop_when_late() -> bool:
        nonlocal timed_out
        timed_out = time.monotonic() > deadline
        return timed_out

    connection.set_progress_handler(stop_when_late, _CHECK_EVERY)
    try:
        cursor = connection.execute(sql)
        return QueryResult(rows=cursor.fetchall() if max_rows is None else cursor.fetchmany(max_rows))
    except (sqlite3.Error, sqlite3.Warning) as error:
        if timed_out:
            return QueryResult(error=f"timed out after {timeout:g} s", timed_out=True)
        return QueryResult(error=str(error))
    finally:
        connection.close()


def read_schema(path: Path) -> dict[str, list[str]]:
    """Return {table: [columns]} for every user table."""
    connection = connect_read_only(path)
    try:
        tables = connection.execute(
            "SELECT name FROM sqlite_master"
            " WHERE type = 'table' AND name NOT LIKE 'sqlite\\_%' ESCAPE '\\' ORDER BY name"
        ).fetchall()
        return {
            table: [
                column
                for (column,) in connection.execute(
                    "SELECT name FROM pragma_table_info(?) ORDER BY cid", (table,)
                )
            ]
            for (table,) in tables
        }
    finally:
        connection.close()

import sqlite3

import pytest

from text2sql.files import read_examples
from text2sql.prepare import Example
from text2sql.prompts import (
    FEW_SHOT_IDS,
    describe_schema,
    pick_examples,
    simple_prompt,
    strong_prompt,
    target_sql,
    training_messages,
)


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "shop.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE Shop (Id INTEGER PRIMARY KEY, "Open Since" TEXT);
        CREATE TABLE Sale (
            Shop_Id INT, "from" DATE, Amount,
            PRIMARY KEY (Shop_Id, "from"),
            FOREIGN KEY (Shop_Id) REFERENCES Shop(Id)
        );
        INSERT INTO Shop VALUES (1, 'secret value');
        """
    )
    connection.close()
    return path


SCHEMA = """\
CREATE TABLE Shop (
  Id integer,
  "Open Since" text,
  PRIMARY KEY (Id)
);

CREATE TABLE Sale (
  Shop_Id int,
  "from" date,
  Amount,
  PRIMARY KEY (Shop_Id, "from"),
  FOREIGN KEY (Shop_Id) REFERENCES Shop (Id)
);"""


def test_schema_shows_types_and_keys_but_no_values(database):
    assert describe_schema(database) == SCHEMA


def test_described_schema_is_valid_sql(database):
    sqlite3.connect(":memory:").executescript(describe_schema(database))


def test_examples_come_from_training_only():
    train = {e.id: e for e in read_examples("train")}
    held_out = {e.db_id for name in ("validation", "test") for e in read_examples(name)}
    chosen = pick_examples(list(train.values()))
    assert [e.id for e in chosen] == list(FEW_SHOT_IDS)
    assert not {e.db_id for e in chosen} & held_out
    assert len({e.db_id for e in chosen}) == len(chosen)


def test_both_prompts_end_with_the_same_message():
    # The only difference between the two is the rules and the solved examples.
    shot = read_examples("train")[0]
    simple = simple_prompt("SCHEMA", "How many?")
    strong = strong_prompt("SCHEMA", "How many?", [("OTHER", shot)])
    assert simple[-1] == strong[-1]
    assert [m["role"] for m in simple] == ["system", "user"]
    assert [m["role"] for m in strong] == ["system", "user", "assistant", "user"]
    assert "  " not in strong[2]["content"]


def test_training_uses_the_prompt_that_evaluation_uses():
    example = Example("1", "a", "How many?", "SELECT count(*)  FROM t ;")
    row = training_messages("SCHEMA", example)
    assert row["prompt"] == simple_prompt("SCHEMA", "How many?")
    assert row["completion"] == [{"role": "assistant", "content": "SELECT count(*) FROM t"}]


def test_target_sql_keeps_a_semicolon_inside_the_query():
    assert target_sql(Example("1", "a", "?", "SELECT ';' FROM t;")) == "SELECT ';' FROM t"

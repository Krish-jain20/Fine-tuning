"""The prompts. Training, evaluation and the demo must all build them here."""

import re
from pathlib import Path

from text2sql.db import connect_read_only
from text2sql.prepare import Example, squash

Message = dict[str, str]

SIMPLE_SYSTEM = "You write SQLite queries."

STRONG_SYSTEM = """\
You are an expert at writing SQLite queries. You get a database schema and a question.
Reply with one SQLite query that answers the question, and nothing else.

Rules:
- Use only the tables and columns in the schema, spelled exactly as shown.
- Return only the columns the question asks for, in the order it asks for them.
- Join tables on their foreign keys, and join only the tables you need.
- Copy names and other text values from the question exactly.
- Add ORDER BY, LIMIT or DISTINCT only when the question calls for it."""

# Chosen by hand from the training split only. Each has its own small database and shows a
# different kind of query, from simple to hard. See docs/decisions.md.
FEW_SHOT_IDS = (
    "train-01780",  # one table, an aggregate
    "train-00221",  # ORDER BY with LIMIT
    "train-00661",  # joins across three tables
    "train-02291",  # GROUP BY with HAVING
    "train-06505",  # NOT IN with a nested query
    "train-05294",  # INTERSECT
)

_PLAIN_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
# SQL keywords that are plausible names, such as the column "from" in Spider. They need quotes.
_KEYWORDS = {
    "case", "check", "default", "from", "group", "index", "join", "left", "limit", "order",
    "primary", "references", "select", "set", "table", "to", "transaction", "union", "values",
    "where",
}  # fmt: skip


def quote_name(name: str) -> str:
    """Add quotes only to a name that SQLite can't read without them."""
    if _PLAIN_NAME.fullmatch(name) and name.lower() not in _KEYWORDS:
        return name
    return '"' + name.replace('"', '""') + '"'


def describe_schema(path: Path) -> str:
    """Write every table as a short CREATE TABLE statement with its types and keys."""
    connection = connect_read_only(path)
    try:
        names = [
            name
            for (name,) in connection.execute(
                "SELECT name FROM sqlite_master"
                " WHERE type = 'table' AND name NOT LIKE 'sqlite\\_%' ESCAPE '\\' ORDER BY rowid"
            )
        ]
        return "\n\n".join(_describe_table(connection, name) for name in names)
    finally:
        connection.close()


def _describe_table(connection, table: str) -> str:
    columns = connection.execute(
        "SELECT name, type, pk FROM pragma_table_info(?) ORDER BY cid", (table,)
    ).fetchall()
    lines = [f"{quote_name(name)} {kind.lower()}".strip() for name, kind, _ in columns]

    key = [quote_name(name) for name, _, pk in sorted(columns, key=lambda c: c[2]) if pk]
    if key:
        lines.append(f"PRIMARY KEY ({', '.join(key)})")

    foreign: dict[int, tuple[str, list[str], list[str]]] = {}
    for number, target, source, column in connection.execute(
        'SELECT id, "table", "from", "to" FROM pragma_foreign_key_list(?) ORDER BY id DESC, seq',
        (table,),
    ):
        _, sources, targets = foreign.setdefault(number, (target, [], []))
        sources.append(quote_name(source))
        if column:
            targets.append(quote_name(column))
    for target, sources, targets in foreign.values():
        end = f" ({', '.join(targets)})" if targets else ""
        lines.append(f"FOREIGN KEY ({', '.join(sources)}) REFERENCES {quote_name(target)}{end}")

    body = ",\n".join(f"  {line}" for line in lines)
    return f"CREATE TABLE {quote_name(table)} (\n{body}\n);"


def user_message(schema: str, question: str) -> Message:
    text = f"Database schema:\n{schema}\n\nQuestion: {question}\n\nWrite the SQLite query."
    return {"role": "user", "content": text}


def simple_prompt(schema: str, question: str) -> list[Message]:
    return [{"role": "system", "content": SIMPLE_SYSTEM}, user_message(schema, question)]


def strong_prompt(
    schema: str, question: str, examples: list[tuple[str, Example]]
) -> list[Message]:
    """Clear rules, then solved examples as earlier turns, then the question."""
    messages = [{"role": "system", "content": STRONG_SYSTEM}]
    for example_schema, example in examples:
        messages.append(user_message(example_schema, example.question))
        messages.append({"role": "assistant", "content": squash(example.query)})
    return [*messages, user_message(schema, question)]


def pick_examples(train: list[Example]) -> list[Example]:
    by_id = {example.id: example for example in train}
    return [by_id[example_id] for example_id in FEW_SHOT_IDS]


def training_messages(schema: str, example: Example) -> dict[str, list[Message]]:
    """One training example: the simple prompt, and the SQL the model should answer with."""
    return {
        "prompt": simple_prompt(schema, example.question),
        "completion": [{"role": "assistant", "content": target_sql(example)}],
    }


def target_sql(example: Example) -> str:
    """The reference query in one consistent style: single spaces, no final semicolon."""
    return squash(example.query).rstrip("; ")

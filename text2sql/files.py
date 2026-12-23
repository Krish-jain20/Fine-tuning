"""Shared paths and small helpers for reading and writing the project's files."""

import json
import os
from pathlib import Path

from text2sql.prepare import Example

ROOT = Path(__file__).resolve().parent.parent
SPIDER = ROOT / "raw" / "spider_data"


def read_examples(split: str) -> list[Example]:
    return [Example(**row) for row in read_jsonl(ROOT / "data" / f"{split}.jsonl")]


def read_jsonl(path: Path) -> list[dict]:
    # Not splitlines(): it also splits on unusual characters that may be inside a string.
    return [json.loads(line) for line in path.read_text("utf-8").split("\n") if line]


def write_text(path: Path, text: str) -> None:
    """Write through a temporary file, so that a crash can't leave half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    partial.write_text(text, encoding="utf-8")
    os.replace(partial, path)


def write_json(path: Path, value: object) -> None:
    write_text(path, json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    write_text(path, "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))


def database_path(spider: Path, db_id: str) -> Path:
    return spider / "database" / db_id / f"{db_id}.sqlite"

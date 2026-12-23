"""Clean Spider and split it so that no database is shared between splits."""

import random
import re
from collections import defaultdict
from dataclasses import asdict, dataclass

SEED = 42
VALIDATION_SHARE = 0.10
# Two databases are treated as copies when they share at least this share of
# their (table, column) names. See docs/decisions.md for how it was chosen.
COPY_THRESHOLD = 0.5

Schema = dict[str, list[str]]


@dataclass(frozen=True)
class Example:
    id: str
    db_id: str
    question: str
    query: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


def squash(text: str) -> str:
    return " ".join(text.split())


def duplicate_key(example: Example) -> tuple[str, str, str]:
    """Ignore question case and spacing. Keep SQL case, because 'USA' and 'usa' differ."""
    return example.db_id, squash(example.question).lower(), squash(example.query)


def find_duplicates(examples: list[Example]) -> dict[str, str]:
    """Map the id of every repeat to the id of the first copy."""
    first: dict[tuple[str, str, str], str] = {}
    repeats = {}
    for example in examples:
        kept = first.setdefault(duplicate_key(example), example.id)
        if kept != example.id:
            repeats[example.id] = kept
    return repeats


def plain_name(name: str) -> str:
    """Make 'ArtistId', 'artist_id' and 'artist_ids' equal, so that renaming hides nothing."""
    return re.sub(r"[^a-z0-9]", "", name.lower()).removesuffix("s")


def schema_similarity(a: Schema, b: Schema) -> float:
    """Shared (table, column) names divided by all (table, column) names (Jaccard)."""
    left, right = (
        {(plain_name(table), plain_name(c)) for table, columns in schema.items() for c in columns}
        for schema in (a, b)
    )
    return len(left & right) / len(left | right) if left | right else 0.0


def similar_pairs(
    schemas: dict[str, Schema], threshold: float = COPY_THRESHOLD
) -> list[tuple[str, str, float]]:
    names = sorted(schemas)
    pairs = [
        (a, b, schema_similarity(schemas[a], schemas[b]))
        for i, a in enumerate(names)
        for b in names[i + 1 :]
    ]
    return sorted((p for p in pairs if p[2] >= threshold), key=lambda p: (-p[2], p[0], p[1]))


def group_copies(
    schemas: dict[str, Schema], threshold: float = COPY_THRESHOLD
) -> list[list[str]]:
    """Put databases that are copies of each other, directly or in a chain, in one group."""
    group_of = {name: {name} for name in schemas}
    for a, b, _ in similar_pairs(schemas, threshold):
        if group_of[a] is not group_of[b]:
            group_of[a] |= group_of[b]
            for name in group_of[b]:
                group_of[name] = group_of[a]
    unique = {id(group): sorted(group) for group in group_of.values()}
    return sorted(unique.values())


def choose_validation_databases(
    groups: list[list[str]], share: float = VALIDATION_SHARE, seed: int = SEED
) -> set[str]:
    """Pick whole groups at random until they hold the wanted share of databases."""
    wanted = round(share * sum(len(group) for group in groups))
    order = sorted(groups)
    random.Random(seed).shuffle(order)
    chosen: set[str] = set()
    for group in order:
        if len(chosen) + len(group) <= wanted:
            chosen.update(group)
    return chosen


_PATTERNS = {
    "join": r"\bjoin\b",
    "group_by": r"\bgroup\s+by\b",
    "nested_or_set": r"\(\s*select\b|\b(?:intersect|union|except)\b",
}


def profile(examples: list[Example]) -> dict[str, float | int]:
    """Counts that show whether the splits are alike. Shares are between 0 and 1."""
    total = len(examples)
    result: dict[str, float | int] = {
        "examples": total,
        "databases": len({example.db_id for example in examples}),
    }
    for name, pattern in _PATTERNS.items():
        hits = sum(bool(re.search(pattern, e.query, re.IGNORECASE)) for e in examples)
        result[f"share_{name}"] = round(hits / total, 3) if total else 0.0
    return result


def count_by_database(examples: list[Example]) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for example in examples:
        counts[example.db_id] += 1
    return dict(sorted(counts.items()))

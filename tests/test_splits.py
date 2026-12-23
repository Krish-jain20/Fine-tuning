"""Checks on the real split files in data/. They need no download."""

import json
from itertools import combinations
from pathlib import Path

import pytest

from text2sql.prepare import COPY_THRESHOLD, Example, find_duplicates, schema_similarity

ROOT = Path(__file__).resolve().parent.parent
NAMES = ("train", "validation", "test")
PAIRS = list(combinations(NAMES, 2))


@pytest.fixture(scope="module")
def splits():
    return {
        name: [
            Example(**json.loads(line))
            for line in (ROOT / "data" / f"{name}.jsonl").read_text("utf-8").splitlines()
        ]
        for name in NAMES
    }


@pytest.fixture(scope="module")
def databases():
    return json.loads((ROOT / "data" / "databases.json").read_text("utf-8"))


@pytest.fixture(scope="module")
def report():
    return json.loads((ROOT / "results" / "data_report.json").read_text("utf-8"))


@pytest.mark.parametrize("a, b", PAIRS)
def test_no_database_is_in_two_splits(splits, a, b):
    assert not {e.db_id for e in splits[a]} & {e.db_id for e in splits[b]}


@pytest.mark.parametrize("a, b", PAIRS)
def test_no_renamed_copy_is_in_two_splits(splits, databases, a, b):
    copies = [
        (left, right)
        for left in {e.db_id for e in splits[a]}
        for right in {e.db_id for e in splits[b]}
        if schema_similarity(databases[left]["schema"], databases[right]["schema"])
        >= COPY_THRESHOLD
    ]
    assert copies == []


@pytest.mark.parametrize("a, b", PAIRS)
def test_no_database_file_is_in_two_splits(splits, databases, a, b):
    left, right = ({databases[e.db_id]["sha256"] for e in splits[name]} for name in (a, b))
    assert not left & right


def test_training_and_validation_have_no_repeats(splits):
    assert find_duplicates(splits["train"] + splits["validation"]) == {}


def test_test_set_is_the_whole_spider_dev_set(splits):
    assert len(splits["test"]) == 1034


def test_nothing_disappeared(splits, report):
    removed = (ROOT / "data" / "removed.jsonl").read_text("utf-8").splitlines()
    kept = len(splits["train"]) + len(splits["validation"])
    assert kept + len(removed) == report["source"]["train_spider.json"]
    assert report["removed_from_training"]["total"] == len(removed)


@pytest.mark.parametrize("name", NAMES)
def test_report_matches_the_files(splits, report, name):
    assert report["splits"][name]["examples"] == len(splits[name])
    assert report["splits"][name]["databases"] == len({e.db_id for e in splits[name]})

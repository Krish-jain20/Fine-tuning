"""The hand-written failure notes must describe real answers from the final test."""

import json
import random

from text2sql.files import ROOT, read_examples, read_jsonl
from text2sql.score import CORRECT

FINAL = ROOT / "results" / "final"


def test_failure_notes_match_the_final_test():
    notes = json.loads((FINAL / "failures.json").read_text("utf-8"))
    scores = {row["id"]: row for row in read_jsonl(FINAL / "simple_test.scores.jsonl")}
    failed = [e for e in read_examples("test") if scores[e.id]["outcome"] != CORRECT]
    rows = [row for group in notes["groups"] for row in group["examples"]]

    assert notes["failures"] == len(failed)
    assert {row["id"] for row in rows} == {e.id for e in random.Random(42).sample(failed, 20)}
    for row in rows:
        assert row["predicted_sql"] == scores[row["id"]]["sql"]
        assert row["outcome"] == scores[row["id"]]["outcome"]

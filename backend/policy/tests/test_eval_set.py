"""The evaluation set is well formed. Expected answers are only allowed on rows verified against a document."""

import json
from pathlib import Path

ROWS = [json.loads(x) for x in (Path(__file__).parent / "eval_questions.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]


def test_fifty_unique_questions():
    assert len(ROWS) == 50
    assert len({r["id"] for r in ROWS}) == 50
    assert len({r["question"] for r in ROWS}) == 50


def test_pre_booking_and_unanswerable_coverage():
    cats = [r["category"] for r in ROWS]
    for needed in ("deductible", "cancellation", "documents", "insurance", "driver"):
        assert sum(c == f"pre_booking.{needed}" for c in cats) >= 3, needed
    assert sum(r["probe_unanswerable"] for r in ROWS) >= 5


def test_no_unverified_expected_answers():
    for r in ROWS:
        if not r["verified"]:
            assert r["expected_answer"] is None and r["expected_clause"] is None and r["expected_page"] is None, r["id"]
        else:
            assert r["source_document"] and isinstance(r["answerable"], bool), r["id"]
            if r["answerable"]:
                assert r["expected_answer"] and r["expected_clause"] and r["expected_page"], r["id"]

"""Evaluate /search answers against tests/eval_questions.jsonl (only rows with "verified": true are scored).

A row is verified when a person has checked it against the original document:
  answerable=true  -> expected_answer, expected_clause (e.g. "§4.2") and expected_page come from the document
  answerable=false -> the document does not answer it (the system must return low confidence, no clauses)

Metrics on verified rows:
  answer_rate        answerable rows answered with confidence >= 0.5
  citation_accuracy  answerable rows whose cited clauses include expected_clause on expected_page
  amount_accuracy    answerable rows where every number of expected_answer appears in the answer or cited clauses
  refusal_accuracy   unanswerable rows answered with low confidence and no clauses

Usage (from backend/policy, with the documents ingested into POLICY_INDEX_DIR):
  python scripts/eval.py                 # score verified rows
  python scripts/eval.py --show-all      # also print the system's answer for every row (to help verification)
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import rag  # noqa: E402
from app.core.textnorm import numbers_in  # noqa: E402

EVAL = Path(__file__).resolve().parents[1] / "tests" / "eval_questions.jsonl"


def cites(res, clause: str, page) -> bool:
    want = clause.strip().lstrip("§")
    for c in res.clauses:
        m = re.search(r"§([\d.]+) \(p\. (\d+)\)", c.ref)
        if m and m.group(1) == want and (page is None or int(m.group(2)) == int(page)):
            return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", type=Path, default=EVAL)
    ap.add_argument("--top-k", type=int, default=3)
    ap.add_argument("--show-all", action="store_true")
    args = ap.parse_args()
    rows = [json.loads(line) for line in args.file.read_text(encoding="utf-8").splitlines() if line.strip()]
    verified = [r for r in rows if r.get("verified")]
    print(f"{len(rows)} questions, {len(verified)} verified, {len(rows) - len(verified)} not verified (not scored)")

    score = {"answered": 0, "cited": 0, "amounts": 0, "answerable": 0, "refused": 0, "unanswerable": 0}
    for r in rows:
        if not (r.get("verified") or args.show_all):
            continue
        try:
            res = rag.answer(r["company_id"], r["question"], args.top_k)
        except rag.PolicyNotFound as e:
            print(f"{r['id']}: {e}")
            return 1
        if args.show_all:
            print(f"\n{r['id']} [{r['category']}] {r['question']}\n  -> ({res.confidence}) {res.answer}\n  refs: {[c.ref for c in res.clauses]}")
        if not r.get("verified"):
            continue
        low = res.confidence < 0.5 or not res.clauses
        if r.get("answerable"):
            score["answerable"] += 1
            score["answered"] += not low
            score["cited"] += bool(r.get("expected_clause")) and cites(res, r["expected_clause"], r.get("expected_page"))
            evidence = res.answer + " " + " ".join(c.text for c in res.clauses)
            score["amounts"] += numbers_in(r.get("expected_answer") or "") <= numbers_in(evidence)
        else:
            score["unanswerable"] += 1
            score["refused"] += low

    def pct(a, b):
        return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "n/a (no verified rows)"

    print("answer_rate      ", pct(score["answered"], score["answerable"]))
    print("citation_accuracy", pct(score["cited"], score["answerable"]))
    print("amount_accuracy  ", pct(score["amounts"], score["answerable"]))
    print("refusal_accuracy ", pct(score["refused"], score["unanswerable"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

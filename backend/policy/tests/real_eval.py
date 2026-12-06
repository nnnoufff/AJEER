"""Evaluation of retrieval and citations on the real documents (tests/eval_real.jsonl).

Ground truth is anchored to the extracted text, never invented: every answerable row has an `evidence` fragment copied
from the document, the page it is on, and the clause it falls in. A retrieved clause is *relevant* to a row when it comes
from the expected document and contains the evidence (token containment >= MATCH, which tolerates OCR noise and a
different clause boundary). Rows whose answer lives in a table are flagged `numbers_checkable: false` because OCR does not
read the table cells reliably: only their row text is matched.

Row fields
  id, category, lang, question
  answerable        true | false
  doc               key in tests/real_corpus.py (answerable rows)
  source_type       regulation | insurance_compulsory | insurance_comprehensive | company_terms | rental_contract | violation_table
  expected_answer   short statement taken from the document (answerable rows)
  expected_numbers  numbers that a correct answer must contain (may be empty)
  numbers_checkable false when the numbers sit in OCR-garbled table cells (skipped in answer correctness)
  evidence          fragment of the document that supports the answer
  expected_clause   clause number printed in the document's own structure ("§35", "§7.3"), or null where the document is unnumbered
  expected_page     page of the PDF (1-based)
  absent_terms      (unanswerable rows) words that must NOT occur in any document of the scope
  checked           "text" = evidence located in the extracted text; "text+image" = also read on the page image
  human_verified    false until a person has confirmed the row against the PDF
"""

from __future__ import annotations

import json
from pathlib import Path

from app.core.textnorm import numbers_in, tokenize

ROWS_FILE = Path(__file__).parent / "eval_real.jsonl"
MATCH = 0.8  # share of the evidence tokens a clause must contain to count as the supporting clause


def load_rows(path: Path = ROWS_FILE) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def evidence_score(text: str, evidence: str) -> float:
    want = set(tokenize(evidence))
    if not want:
        return 0.0
    return len(want & set(tokenize(text))) / len(want)


def is_relevant(clause: dict, row: dict) -> bool:
    """clause: a stored clause dict (doc_id, text, page, ref, ...)."""
    return clause["doc_id"] == row["doc"] and evidence_score(clause["text"], row["evidence"]) >= MATCH


def first_relevant_rank(hits: list, row: dict) -> int | None:
    for i, h in enumerate(hits, start=1):
        if is_relevant(h.clause, row):
            return i
    return None


def answer_has_numbers(answer: str, row: dict) -> bool | None:
    want = {float(n) for n in row.get("expected_numbers", [])}
    if not want or row.get("numbers_checkable") is False:
        return None
    return want <= numbers_in(answer)

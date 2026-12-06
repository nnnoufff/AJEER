"""Retrieval and citation evaluation on the real documents (tests/eval_real.jsonl, data/raw/policy).

Indexes every document into a temporary Chroma index (per-issuer scopes and one combined scope), then for each question:
  answerable   Recall@1/3/5 and MRR of the supporting clause in rag.search(); whether rag.answer() answered (confidence
               >= 0.5), whether its first cited clause is the supporting clause on the right page (citation
               correctness), whether the answer holds the expected numbers (only where the numbers are checkable)
  unanswerable whether the service handed over (confidence < 0.5 and no clauses)
A supporting clause = from the expected document and containing the row's evidence (tests/real_eval.py).

Answer correctness without an LLM judge: the answer is a verbatim quote of the cited clause, so "correct" means the
quote carries the expected numbers / the supporting evidence. This is a proxy, not a semantic judgement; with
LLM_API_KEY set the answer is LLM-written and the proxy is weaker. A live LLM run is NOT RUN unless a key is present.

Usage (from backend/policy):
  python scripts/eval_real.py                  # hybrid (BM25 + multilingual-e5) in both scopes
  python scripts/eval_real.py --bm25-only      # ablation without embeddings
  python scripts/eval_real.py --json out.json  # machine-readable per-row results
"""

import argparse
import json
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
sys.stdout.reconfigure(encoding="utf-8")

import real_corpus as rc  # noqa: E402
import real_eval as ev  # noqa: E402
from app.config import settings  # noqa: E402
from app.core import embeddings, llm, rag, store, vectors  # noqa: E402
from app.core.textnorm import for_search  # noqa: E402


def cited_page(ref: str) -> int | None:
    m = re.search(r"\(p\. (\d+)\)|p\. (\d+) ", ref)
    return int(m.group(1) or m.group(2)) if m else None


def run_row(row: dict, scope: str, top_k: int = 10) -> dict:
    out = {"id": row["id"], "scope": scope, "category": row["category"], "answerable": row["answerable"], "source_type": row.get("source_type")}
    res = rag.answer(scope, row["question"], 3)
    out["confidence"] = res.confidence
    out["needs_staff"] = res.confidence < 0.5 or not res.clauses
    out["refs"] = [c.ref for c in res.clauses]
    out["answer"] = res.answer[:200]
    if not row["answerable"]:
        out["handover_ok"] = out["needs_staff"]
        return out
    hits = rag.search(scope, row["question"], top_k)
    rank = ev.first_relevant_rank(hits, row)
    out["rank"] = rank
    out["recall@1"], out["recall@3"], out["recall@5"] = (bool(rank and rank <= k) for k in (1, 3, 5))
    out["mrr"] = 1 / rank if rank else 0.0
    label = rc.BY_KEY[row["doc"]].label
    pages = set(row.get("evidence_pages") or [row["expected_page"]])
    out["answered"] = not out["needs_staff"]
    first = res.clauses[0] if res.clauses else None
    out["cite_first_ok"] = bool(
        first and first.ref.startswith(label) and ev.evidence_score(first.text, row["evidence"]) >= ev.MATCH and cited_page(first.ref) in pages
    )
    out["cite_any_ok"] = any(
        c.ref.startswith(label) and ev.evidence_score(c.text, row["evidence"]) >= ev.MATCH and cited_page(c.ref) in pages for c in res.clauses
    )
    out["numbers_ok"] = ev.answer_has_numbers(res.answer, row)
    out["answer_has_evidence"] = ev.evidence_score(res.answer, row["evidence"]) >= 0.5
    return out


def pct(a: int, b: int) -> str:
    return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "n/a"


def summarize(results: list[dict], title: str) -> dict:
    ans = [r for r in results if r["answerable"]]
    un = [r for r in results if not r["answerable"]]
    s = {
        "title": title,
        "answerable": len(ans),
        "unanswerable": len(un),
        "recall@1": sum(r["recall@1"] for r in ans),
        "recall@3": sum(r["recall@3"] for r in ans),
        "recall@5": sum(r["recall@5"] for r in ans),
        "mrr": round(sum(r["mrr"] for r in ans) / len(ans), 3) if ans else None,
        "answered": sum(r["answered"] for r in ans),
        "cite_first_ok": sum(r["cite_first_ok"] for r in ans),
        "cite_any_ok": sum(r["cite_any_ok"] for r in ans),
        "numbers_checked": sum(r["numbers_ok"] is not None for r in ans),
        "numbers_ok": sum(bool(r["numbers_ok"]) for r in ans),
        "answer_has_evidence": sum(r["answer_has_evidence"] for r in ans),
        "handover_ok": sum(r["handover_ok"] for r in un),
    }
    print(f"\n## {title}")
    print(f"answerable {s['answerable']}, unanswerable {s['unanswerable']}")
    print(f"Recall@1 {pct(s['recall@1'], len(ans))}  Recall@3 {pct(s['recall@3'], len(ans))}  Recall@5 {pct(s['recall@5'], len(ans))}  MRR@10 {s['mrr']}")
    print(f"answered (confidence>=0.5) {pct(s['answered'], len(ans))}")
    print(f"citation correct: first cited clause {pct(s['cite_first_ok'], len(ans))}, any of the cited clauses {pct(s['cite_any_ok'], len(ans))}")
    print(f"answer carries expected numbers {pct(s['numbers_ok'], s['numbers_checked'])} (rows where numbers are checkable); answer holds the evidence {pct(s['answer_has_evidence'], len(ans))}")
    print(f"handover on unanswerable {pct(s['handover_ok'], len(un))}")
    by = defaultdict(list)
    for r in ans:
        by[r["category"]].append(r)
    print("by category (Recall@5 / first citation correct):")
    for cat, rs in sorted(by.items()):
        print(f"  {cat:22} n={len(rs):2}  R@5 {sum(r['recall@5'] for r in rs)}/{len(rs)}  cite {sum(r['cite_first_ok'] for r in rs)}/{len(rs)}")
    by = defaultdict(list)
    for r in ans:
        by[r["source_type"]].append(r)
    print("by source type (Recall@5 / first citation correct):")
    for cat, rs in sorted(by.items()):
        print(f"  {cat:22} n={len(rs):2}  R@5 {sum(r['recall@5'] for r in rs)}/{len(rs)}  cite {sum(r['cite_first_ok'] for r in rs)}/{len(rs)}")
    return s


def check_unanswerable_terms(rows: list[dict]) -> list[str]:
    """Unanswerable rows are only honest when their key terms occur in none of the documents."""
    corpus = for_search(" ".join(rc.text(d) for d in rc.DOCS))
    return [f"{r['id']}: {t!r} occurs in the documents" for r in rows if not r["answerable"] for t in r.get("absent_terms", []) if for_search(t) in corpus]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bm25-only", action="store_true")
    ap.add_argument("--json", type=Path)
    ap.add_argument("--show-misses", action="store_true")
    ap.add_argument("--index-dir", type=Path, help="keep the index here and reuse it on the next run (delete it after changing OCR or segmentation)")
    args = ap.parse_args()
    if not rc.available():
        print(f"The raw documents are not all under {rc.RAW}; nothing to evaluate.")
        return 2
    rows = ev.load_rows()
    problems = check_unanswerable_terms(rows)
    if problems:
        print("INVALID unanswerable rows:", *problems, sep="\n  ")
        return 1
    if args.bm25_only:
        settings.embedding_model = ""
    mode = "BM25 only" if not embeddings.semantic_enabled() else f"hybrid BM25 + {settings.embedding_model} (RRF)"
    print(f"mode: {mode}; LLM: {'configured (' + (settings.llm_model or 'default') + ')' if llm.enabled() else 'NOT configured (extractive answers only; live LLM NOT RUN)'}")
    allres: dict[str, list[dict]] = {"per-issuer scope": [], "combined scope (EVAL-ALL)": []}
    tmp_ctx = tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if not args.index_dir else None  # Windows keeps Chroma files open
    index_dir = args.index_dir or Path(tmp_ctx.name)
    index_dir.mkdir(parents=True, exist_ok=True)
    settings.index_dir = str(index_dir)
    if not (index_dir / "clauses" / f"{rc.COMBINED_SCOPE}.json").exists():
        rc.index_all()
    else:
        print(f"reusing the index in {index_dir}")
    print({s_: len(store.load_clauses(s_)["clauses"]) for s_ in sorted({d.scope for d in rc.DOCS} | {rc.COMBINED_SCOPE})}, "clauses per scope")
    for row in rows:
        if row["answerable"]:
            allres["per-issuer scope"].append(run_row(row, rc.BY_KEY[row["doc"]].scope))
            allres["combined scope (EVAL-ALL)"].append(run_row(row, rc.COMBINED_SCOPE))
        else:  # an unanswerable question is asked in every scope that has documents
            for sc, key in (("EVAL-THEEB", "per-issuer scope"), ("EVAL-HERTZ", "per-issuer scope"), ("EVAL-TGA", "per-issuer scope"), ("EVAL-SAMA", "per-issuer scope"), ("EVAL-LOGISTI", "per-issuer scope"), (rc.COMBINED_SCOPE, "combined scope (EVAL-ALL)")):
                allres[key].append(run_row(row, sc))
    vectors.reset_client()  # release the Chroma files before the temporary folder is removed
    if tmp_ctx:
        tmp_ctx.cleanup()
    summary = {title: summarize(rs, f"{title}  [{mode}]") for title, rs in allres.items()}
    if args.show_misses:
        for title, rs in allres.items():
            for r in rs:
                if r["answerable"] and not r["recall@5"]:
                    print(f"MISS {title} {r['id']} rank={r['rank']} refs={r['refs']}")
                if not r["answerable"] and not r["handover_ok"]:
                    print(f"NO-HANDOVER {title} {r['id']} {r['scope']} conf={r['confidence']} refs={r['refs'][:2]}")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps({"mode": mode, "summary": summary, "rows": allres}, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

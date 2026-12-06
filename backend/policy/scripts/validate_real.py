"""Validate the ingestion pipeline on the real documents (data/raw/policy, git-ignored) and print a per-document report.

For every document: extraction (text layer vs OCR), pages read, pages that came back (nearly) empty, clauses created,
pages without a clause, how many clauses carry a number, errors, and what the term extractor makes of it. Nothing is
skipped silently: a page with little text is listed with its character count so a person can look at it.

Usage (from backend/policy):
  python scripts/validate_real.py                 # extraction + segmentation + terms (needs Tesseract; OCR is cached)
  python scripts/validate_real.py --index         # also index into a temporary Chroma index and test retrieval/isolation
  python scripts/validate_real.py --json out.json # machine-readable copy of the report
"""

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
sys.stdout.reconfigure(encoding="utf-8")

import real_corpus as rc  # noqa: E402
from app.core import extract, ocr, rag, vectors  # noqa: E402
from app.core.segment import segment  # noqa: E402
from app.core.textnorm import PAGE_BREAK, meaningful_chars  # noqa: E402

THIN = 100  # characters; a page below this is listed for a human look (cover, divider, logo page, or an OCR miss)


def report_one(doc: rc.Doc) -> dict:
    r: dict = {"key": doc.key, "title": doc.title, "source_type": doc.source_type, "ok": False, "errors": []}
    path = rc.find(doc)
    if path is None:
        r["errors"].append("PDF not found (hash lookup)")
        return r
    t0 = time.time()
    try:
        pages = rc.pages(doc)
    except ocr.OCRError as e:
        r["errors"].append(f"[{e.code}] {e.message}")
        return r
    r["extract_seconds"] = round(time.time() - t0, 1)  # ~0 when served from the page cache
    methods: dict[str, int] = {}
    for p in pages:
        methods[p["method"]] = methods.get(p["method"], 0) + 1
    r["pages_expected"], r["pages_read"], r["methods"] = doc.pages, len(pages), methods
    r["ocr_needed"] = methods.get("ocr", 0) > 0
    r["thin_pages"] = [{"page": p["p"], "method": p["method"], "chars": meaningful_chars(p["text"])} for p in pages if meaningful_chars(p["text"]) < THIN]
    text = PAGE_BREAK.join(p["text"] for p in pages)
    r["words"] = len(text.split())
    segs = segment(text)
    r["clauses"] = len(segs)
    r["numbered_clauses"] = sum(1 for s in segs if s.number)
    covered = {s.page for s in segs}
    r["pages_without_clause"] = [p["p"] for p in pages if p["p"] not in covered]
    r["longest_clause_chars"] = max((len(s.text) for s in segs), default=0)
    if doc.source_type == "regulation":
        arts = sorted({int(s.number) for s in segs if s.number and "." not in s.number})
        r["article_numbers_found"] = len(arts)
        r["article_numbers_missing"] = [n for n in range(1, (arts[-1] if arts else 0) + 1) if n not in arts]
    if doc.source_type in ("company_terms", "insurance_compulsory", "insurance_comprehensive", "rental_contract"):
        try:
            terms, ev = extract.extract_with_evidence(doc.scope, text)
            r["terms"] = {k: v for k, v in terms.model_dump(mode="json", exclude={"clauses", "company_id"}).items() if v not in (None, [])}
            r["terms_unknown"] = [k for k in ("deductible_sar", "daily_rate_sar", "min_driver_age", "additional_drivers_allowed", "free_cancel_hours", "early_return_refund") if getattr(terms, k, None) is None]
        except extract.InsuranceTypeUndetermined as e:
            r["terms"] = None
            r["terms_note"] = f"insurance_type not stated unambiguously ({len(e.found)} mentions): upload would return 422 insurance_type_not_found"
    r["ok"] = len(pages) == doc.pages and not r["errors"]
    return r


def print_report(rows: list[dict]) -> None:
    for r in rows:
        print(f"\n== {r['key']}  ({r['source_type']})\n   {r['title']}")
        if r["errors"]:
            print("   ERRORS:", r["errors"])
            continue
        print(f"   read OK: {r['ok']}  pages {r['pages_read']}/{r['pages_expected']}  methods {r['methods']}  OCR needed: {r['ocr_needed']}  words {r['words']}")
        print(f"   clauses {r['clauses']} (numbered {r['numbered_clauses']}), longest {r['longest_clause_chars']} chars, pages without a clause: {r['pages_without_clause'] or 'none'}")
        print(f"   thin pages (<{THIN} chars): {r['thin_pages'] or 'none'}")
        if "article_numbers_found" in r:
            print(f"   article numbers found {r['article_numbers_found']}, missing from the sequence: {r['article_numbers_missing'] or 'none'}")
        if "terms" in r:
            print("   terms:", json.dumps(r["terms"], ensure_ascii=False) if r["terms"] is not None else r["terms_note"])
            if r.get("terms_unknown"):
                print("   terms not stated/found:", r["terms_unknown"])


def check_retrieval(rows: list[dict]) -> dict:
    """Index everything into a temporary Chroma index; test search, scope isolation and the combined scope."""
    from app.config import settings
    from app.core import embeddings, store

    out: dict = {"semantic_enabled": embeddings.semantic_enabled(), "model": embeddings.get_embedder().name if embeddings.semantic_enabled() else None}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:  # Windows keeps Chroma files open
        settings.index_dir = tmp
        t0 = time.time()
        rc.index_all()
        out["index_seconds"] = round(time.time() - t0, 1)
        sizes = {s: len(store.load_clauses(s)["clauses"]) for s in sorted({d.scope for d in rc.DOCS} | {rc.COMBINED_SCOPE})}
        out["clauses_per_scope"] = sizes
        # isolation: a Hertz-only fact must not be found in Theeb's scope, and vice versa
        checks = []
        for scope, other, q, marker in [
            ("EVAL-THEEB", "EVAL-HERTZ", "هل رسوم الإيجار بالدفع عبر فيزا وماستر كارد بالريال السعودي؟", "Hertz"),
            ("EVAL-HERTZ", "EVAL-THEEB", "ما مبلغ وديعة التأمين المعتمدة مسبقا على بطاقة الائتمان؟", "Theeb"),
        ]:
            hits = rag.search(scope, q, 5)
            leaked = [h.clause["ref"] for h in hits if marker in h.clause["ref"]]
            checks.append({"scope": scope, "question": q, "leaked_refs_from_other_company": leaked, "isolated": not leaked})
        try:
            rag.search("EVAL-NOPE", "x", 3)
            checks.append({"scope": "EVAL-NOPE", "isolated": False, "note": "unknown scope did not raise"})
        except rag.PolicyNotFound:
            checks.append({"scope": "EVAL-NOPE", "isolated": True, "note": "unknown scope raises PolicyNotFound (HTTP 404)"})
        out["isolation"] = checks
        # refs shown to users are from the right document
        for scope in ("EVAL-THEEB", "EVAL-HERTZ", rc.COMBINED_SCOPE):
            docs = store.load_clauses(scope)["documents"]
            out.setdefault("documents", {})[scope] = {k: v["clauses"] for k, v in docs.items()}
        vectors.reset_client()
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--index", action="store_true")
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    if not rc.available():
        print(f"The raw documents are not all under {rc.RAW}; nothing to validate.")
        return 2
    if args.index:
        # On Windows, loading the embedding model after the Tesseract/PIL probe segfaults (native-library clash):
        # load the model first.
        from app.core import embeddings

        if embeddings.semantic_enabled():
            embeddings.get_embedder()
    print("OCR:", ocr.ocr_status())
    rows = [report_one(d) for d in rc.DOCS]
    print_report(rows)
    full = {"documents": rows}
    if args.index:
        full["retrieval"] = check_retrieval(rows)
        print("\n== retrieval/isolation\n", json.dumps(full["retrieval"], ensure_ascii=False, indent=1))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(full, ensure_ascii=False, indent=1), encoding="utf-8")
    bad = [r["key"] for r in rows if not r["ok"]]
    print("\nSUMMARY:", f"{len(rows) - len(bad)}/{len(rows)} documents read in full" + (f"; problems: {bad}" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())

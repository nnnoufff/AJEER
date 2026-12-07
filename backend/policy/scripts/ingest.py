"""Ingest real policy documents from the raw data folder (git-ignored) into the policy index.

Layout (suggested):  data/raw/policy/<company_id>/<doc_type>/<file>.pdf
doc_type keeps document kinds apart (a regulation is never a company's own policy):
  company_policy           the rental company's own terms / agreement   (terms are extracted from this one)
  comprehensive_insurance  an insurer's comprehensive terms used by the company
  compulsory_insurance     the unified compulsory motor (third-party) policy
  tga_regulation           TGA rental regulation (index it under its own scope id, e.g. REG-TGA)

Examples (from backend/policy):
  python scripts/ingest.py --company-id CO-01 --doc-type company_policy ../../data/raw/policy/CO-01/company_policy/terms.pdf
  python scripts/ingest.py --company-id REG-TGA --doc-type tga_regulation ../../data/raw/policy/REG-TGA/tga_regulation/*.pdf
  python scripts/ingest.py ... --dump-text ../../data/processed/policy   # write the extracted text per page for checking

Converted violation tables (docs/converted/*.md, marker line "AJEER-CONVERTED: violation-table"): index each table in
its OWN scope so the private-car and the apps violations are never retrieved for one another, e.g.
  python scripts/ingest.py --company-id REG-TGA-VIOL-PRIVATE --doc-type violation_table docs/converted/tga_violations_private_car.md
  python scripts/ingest.py --company-id REG-TGA-VIOL-APPS    --doc-type violation_table docs/converted/tga_violations_apps.md
Their citations name the violation reference and the page of the ORIGINAL PDF ("... §12 (p. 4)").
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import converted, extract, ocr, rag, store  # noqa: E402
from app.core.textnorm import PAGE_BREAK  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--company-id", required=True)
    ap.add_argument("--doc-type", required=True, choices=sorted(store.DOC_TYPES))
    ap.add_argument("--dump-text", type=Path, help="folder for <file>.pages.txt (page-marked extracted text)")
    ap.add_argument("files", nargs="+", type=Path)
    args = ap.parse_args()
    store.check_company_id(args.company_id)
    if args.doc_type == "company_policy" and len(args.files) > 1:
        ap.error("company_policy takes one file: one policy per company (a second upload replaces the first)")

    for path in args.files:
        print(f"== {path.name}")
        raw_text = path.read_text(encoding="utf-8-sig") if path.suffix.lower() in (".md", ".txt") else ""
        if converted.is_converted(raw_text):  # readable copy of a violation table: parsed per violation, no OCR, no terms
            if args.doc_type != "violation_table":
                print("   FAILED a converted violation table must be ingested with --doc-type violation_table")
                return 1
            meta = converted.header(raw_text)
            policy_id = rag.index_policy(args.company_id, raw_text, doc_name=path.name, doc_type="violation_table", doc_id=meta["slug"].lower(), label=meta.get("label"))
            n = sum(1 for c in store.load_clauses(args.company_id)["clauses"] if c["policy_id"] == policy_id)
            print(f"   indexed {n} violations as {policy_id} in scope {args.company_id} (citations: {meta.get('label')} §<violation> (p. <original PDF page>))")
            continue
        try:
            pages = ocr.extract_pages(path.read_bytes(), path.name)
        except ocr.OCRError as e:
            print(f"   FAILED [{e.code}] {e.message}")
            return 1
        print(f"   pages: {len(pages)}  methods: {sorted({p.method for p in pages})}")
        text = PAGE_BREAK.join(p.text for p in pages)
        if args.dump_text:
            args.dump_text.mkdir(parents=True, exist_ok=True)
            out = args.dump_text / f"{path.stem}.pages.txt"
            out.write_text("".join(f"\n===== page {p.number} ({p.method}) =====\n{p.text}" for p in pages), encoding="utf-8")
            print(f"   text -> {out}")
        policy_id = rag.index_policy(args.company_id, text, doc_name=path.name, doc_type=args.doc_type)
        n = sum(1 for c in store.load_clauses(args.company_id)["clauses"] if c["policy_id"] == policy_id)
        print(f"   indexed {n} clauses as {policy_id} ({args.doc_type})")
        if args.doc_type == "company_policy":
            try:
                terms = extract.extract_terms(args.company_id, text)
            except extract.InsuranceTypeUndetermined as e:
                print(f"   TERMS NOT SAVED: {e}")
                for f in e.found:
                    print(f"     - {f['value']}: {f['ref']}: {f['quote'][:120]}")
                continue
            extract.save_terms(terms)
            print("   terms:", json.dumps(terms.model_dump(mode="json", exclude={"clauses"}), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

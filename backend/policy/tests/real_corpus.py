"""The real Saudi documents used to validate ingestion and retrieval (never committed).

The PDFs live in `data/raw/policy/<category>/...` (git-ignored; `POLICY_RAW_DIR` overrides). This module only holds
non-sensitive metadata: what each file is, its SHA-256 (files are found by hash, so renaming a file is harmless),
and the *evaluation-only* scope each one is indexed under.

The scopes (EVAL-*) are placeholders for the harness. They are NOT company ids: no real company id exists yet for
Theeb, Hertz or Logisti. Replace them (or ask Member 4 which ids the gateway uses) before indexing for real.

Extracted pages are cached in `data/processed/policy/pages/` (git-ignored) because OCR of the scans takes minutes.
Delete that folder after changing the OCR code.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
RAW = Path(os.getenv("POLICY_RAW_DIR", REPO / "data" / "raw" / "policy"))
CACHE = Path(os.getenv("POLICY_PAGE_CACHE", REPO / "data" / "processed" / "policy" / "pages"))
CACHE_REV = "2"  # bump when the extraction code changes in a way that changes the text


@dataclass(frozen=True)
class Doc:
    key: str
    folder: str  # under RAW
    sha256: str
    title: str
    issuer: str  # as printed in the document; "not stated" when it is not
    source_type: str  # regulation | insurance_compulsory | insurance_comprehensive | company_terms | rental_contract | violation_table
    doc_type: str  # app.core.store.DOC_TYPES key
    scope: str  # evaluation-only scope id (NOT a company id)
    label: str  # citation label
    lang: str
    pages: int


DOCS: list[Doc] = [
    Doc("theeb_tc", "rental_contracts/theeb", "f1f4b33e368f71b2301a7f87c326b63b688dd32ceccbc846acfda796cf978f40",
        "الشروط والأحكام لشركة ذيب (Theeb terms and conditions)", "Theeb (named in the text)", "company_terms",
        "company_policy", "EVAL-THEEB", "Theeb T&C", "ar", 4),
    Doc("hertz_tc", "rental_contracts/hertz", "b1398c7d0ae5fd042ccc90f8c8fa372cf6e8fd829247a8f3d911505741a5406d",
        "الشروط والأحكام لشركة هرتز (Hertz Saudi Arabia terms and conditions)", "Hertz Saudi Arabia (named in the text)",
        "company_terms", "company_policy", "EVAL-HERTZ", "Hertz T&C", "ar", 6),
    Doc("logisti_contract", "rental_contracts/logisti", "1730e5cad61e62823979efce75b9026e3bc0f0f371c0986463aa0fe5aca4256b",
        "عقد تأجير سيارة (لوجيستي) / Car Lease Contract", "Logisti (contract form on the Tajeer platform)", "rental_contract",
        "rental_contract", "EVAL-LOGISTI", "Logisti contract", "ar+en", 3),
    Doc("tga_reg_apps", "regulations/tga", "9be6df679dc4a4331512cdc0191bbf17c27fbb3079af1f6f5b85f4ba5be3a70e",
        "اللائحة التنفيذية لأنشطة تأجير السيارات الخاصة والوساطة في تأجير السيارات الخاصة عبر التطبيقات الإلكترونية",
        "Transport General Authority (TGA)", "regulation", "tga_regulation", "EVAL-TGA", "TGA regulation (apps)", "ar", 23),
    Doc("tga_reg_private", "regulations/tga", "6737613969c75b58f208f0f61e38a1b1a5344ab3e2a742919b3e911efdac273c",
        "اللائحة التنفيذية لنشاط تأجير السيارات الخاصة ونشاط الوساطة في تأجير السيارات الخاصة",
        "Transport General Authority (TGA)", "regulation", "tga_regulation", "EVAL-TGA", "TGA regulation (private)", "ar", 25),
    Doc("sama_compulsory", "insurance/sama", "e1519ec1344a79f650b17e1b84ef82f4c7c046cc502a2a7d95fb830a1174ab30",
        "الوثيقة الموحدة للتأمين الإلزامي على المركبات / The Unified Compulsory Motor Insurance Policy",
        "Saudi Central Bank (SAMA)", "insurance_compulsory", "compulsory_insurance", "EVAL-SAMA", "Compulsory insurance",
        "ar+en", 27),
    Doc("sama_comprehensive", "insurance/sama", "4373767033c6785004f476faa96527921cbfe062b95e7ccedb4af54fb3cae2a5",
        "قواعد التأمين الشامل للمركبات / Comprehensive Motor Insurance Rules", "Saudi Central Bank (SAMA)",
        "insurance_comprehensive", "comprehensive_insurance", "EVAL-SAMA", "Comprehensive insurance", "ar+en", 20),
    Doc("viol_apps", "violation_tables/tga", "3c1694ffbaa5a4a46916a30a7274e4ba62ed6f21aaac245f912aa772c182b507",
        "جدول تصنيف المخالفات والعقوبات (لائحة الأنشطة عبر التطبيقات الإلكترونية)",
        "not stated in the file (belongs to the TGA apps regulation)", "violation_table", "violation_table",
        "EVAL-TGA", "Violations (apps)", "ar", 12),
    Doc("viol_private", "violation_tables/tga", "b55d77d7c2d1c3560469e693f7453cb8f389022f3b3ac963b28c475f684bbd4e",
        "جدول تصنيف المخالفات والعقوبات (لائحة نشاط تأجير السيارات الخاصة ونشاط الوساطة)",
        "not stated in the file (belongs to the TGA private-car regulation)", "violation_table", "violation_table",
        "EVAL-TGA", "Violations (private)", "ar", 17),
]
BY_KEY = {d.key: d for d in DOCS}
COMBINED_SCOPE = "EVAL-ALL"  # every document in one scope (a company that keeps its own terms, insurance and the regulations)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find(doc: Doc) -> Path | None:
    """The PDF with this document's hash in its folder (None when the raw data is not on this machine)."""
    folder = RAW / doc.folder
    if not folder.is_dir():
        return None
    for p in sorted(folder.glob("*.pdf")):
        if _sha(p) == doc.sha256:
            return p
    return None


def available() -> bool:
    return all(find(d) for d in DOCS)


def pages(doc: Doc) -> list[dict]:
    """[{"p": 1, "method": "ocr"|"text", "text": ...}] from the real extractor (cached on disk)."""
    from app.config import settings
    from app.core import ocr

    path = find(doc)
    if path is None:
        raise FileNotFoundError(f"{doc.key}: PDF with sha256 {doc.sha256[:12]}... not found under {RAW / doc.folder}")
    cache = CACHE / f"{doc.sha256[:16]}.{settings.ocr_dpi}dpi.r{CACHE_REV}.json"
    if cache.is_file():
        return json.loads(cache.read_text(encoding="utf-8"))
    out = [{"p": p.number, "method": p.method, "text": p.text} for p in ocr.extract_pages(path.read_bytes(), path.name)]
    CACHE.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def text(doc: Doc) -> str:
    from app.core.textnorm import PAGE_BREAK

    return PAGE_BREAK.join(p["text"] for p in pages(doc))


def index_all(combined: bool = True, per_doc: bool = True) -> None:
    """Index every document: under its own EVAL scope (shared by documents of one issuer) and in EVAL-ALL."""
    from app.core import rag

    for d in DOCS:
        t = text(d)
        if per_doc:
            rag.index_policy(d.scope, t, doc_name=d.title[:120], doc_type=d.doc_type, doc_id=d.key, label=d.label)
        if combined:
            rag.index_policy(COMBINED_SCOPE, t, doc_name=d.title[:120], doc_type=d.doc_type, doc_id=d.key, label=d.label)

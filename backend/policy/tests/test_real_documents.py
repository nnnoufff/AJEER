"""Ingestion, retrieval and citations on the real Saudi documents.

The PDFs are never committed: they live in data/raw/policy (git-ignored, POLICY_RAW_DIR overrides) and are found by
SHA-256. These tests skip when the documents or Tesseract (ara+eng) are missing, so CI without the data stays green.
OCR of the scans takes minutes the first time; the extracted pages are cached in data/processed/policy/pages.

Thresholds sit a few points under the measured values (see docs/REAL_DOCUMENTS.md) so a regression fails and noise does not.
Run:  MOCK=true pytest -m real tests/test_real_documents.py
"""

import pytest

from app.config import settings
from app.core import embeddings, extract, rag, store, vectors
from app.core.segment import segment
from app.core.textnorm import PAGE_BREAK, for_search, meaningful_chars
from tests import real_corpus as rc
from tests import real_eval as ev
from tests.conftest import real_embedding_model, tesseract_ready

pytestmark = [
    pytest.mark.real,
    pytest.mark.skipif(not rc.available(), reason="real documents not found under data/raw/policy"),
    pytest.mark.skipif(not tesseract_ready(), reason="Tesseract with ara+eng is not installed"),
]

KNOWN_ARTICLE_GAPS = {"tga_reg_apps": [31], "tga_reg_private": [53]}  # OCR lost the heading; listed, not hidden
KNOWN_PAGES_WITHOUT_CLAUSE = {"tga_reg_private": [2, 5]}  # table of contents / near-empty divider


@pytest.fixture(scope="module")
def rows():
    return ev.load_rows()


@pytest.fixture(scope="module")
def indexed(tmp_path_factory):
    """All documents indexed once (BM25 only: deterministic and fast) into a temporary persistent index."""
    mp = pytest.MonkeyPatch()
    mp.setattr(settings, "index_dir", str(tmp_path_factory.mktemp("real_index")))
    mp.setattr(settings, "embedding_model", "")
    mp.setattr(settings, "llm_api_key", "")
    mp.setattr(settings, "mock", True)
    rag._corpora.clear()
    rag._synced.clear()
    vectors.reset_client()
    embeddings.set_embedder(None)
    rc.index_all()
    yield
    embeddings.set_embedder(None)
    vectors.reset_client()
    rag._corpora.clear()
    rag._synced.clear()
    mp.undo()


# ---- extraction and segmentation (per document) ---------------------------------------------------------------------


@pytest.mark.parametrize("doc", rc.DOCS, ids=lambda d: d.key)
def test_every_page_is_read_and_none_is_silently_dropped(doc):
    pages = rc.pages(doc)
    assert [p["p"] for p in pages] == list(range(1, doc.pages + 1))
    assert any(p["method"] == "ocr" for p in pages)  # all nine files need OCR (scans, or a garbled text layer)
    thin = [p["p"] for p in pages if meaningful_chars(p["text"]) < 100]
    assert len(thin) <= 2, f"{doc.key}: pages with almost no text: {thin}"  # covers / dividers, listed in the report


@pytest.mark.parametrize("doc", rc.DOCS, ids=lambda d: d.key)
def test_text_is_arabic_and_in_reading_order(doc):
    t = rc.text(doc)
    arabic = sum("؀" <= c <= "ۿ" for c in t)
    assert arabic > 0.4 * sum(c.isalpha() for c in t)
    # the swapped-ligature fault of the text layer ("ام ل" for ال) must be gone after OCR
    assert t.count("ام ل") < 5 and "اإل" not in t


@pytest.mark.parametrize("doc", rc.DOCS, ids=lambda d: d.key)
def test_each_page_has_a_clause_with_its_page_number(doc):
    segs = segment(rc.text(doc))
    pages = {p["p"] for p in rc.pages(doc)}
    assert {s.page for s in segs} <= pages
    missing = sorted(pages - {s.page for s in segs})
    assert missing == KNOWN_PAGES_WITHOUT_CLAUSE.get(doc.key, [])


@pytest.mark.parametrize("key", ["tga_reg_apps", "tga_reg_private"])
def test_regulation_articles_are_numbered_in_sequence(key):
    segs = segment(rc.text(rc.BY_KEY[key]))
    found = sorted({int(s.number) for s in segs if s.number and "." not in s.number})
    gaps = [n for n in range(1, found[-1] + 1) if n not in found]
    assert gaps == KNOWN_ARTICLE_GAPS[key]
    assert found[-1] >= 50


def test_article_numbers_match_the_printed_headings():
    """Spot checks read on the page images: the clause numbered 26 of the private-car regulation is on p. 13, etc."""
    segs = segment(rc.text(rc.BY_KEY["tga_reg_private"]))
    by_number = {}
    for s in segs:
        by_number.setdefault(s.number, s.page)
    assert by_number["26"] == 13 and by_number["39"] == 17 and by_number["42"] == 19


# ---- term extraction: nothing is assumed ----------------------------------------------------------------------------

NO_TYPE = ["theeb_tc", "hertz_tc", "logisti_contract", "sama_compulsory", "sama_comprehensive"]


@pytest.mark.parametrize("key", NO_TYPE)
def test_insurance_type_is_never_assumed_when_the_document_does_not_state_it(key):
    doc = rc.BY_KEY[key]
    with pytest.raises(extract.InsuranceTypeUndetermined):
        extract.extract_with_evidence(doc.scope, rc.text(doc))


# ---- evaluation set integrity ---------------------------------------------------------------------------------------


def test_eval_rows_are_anchored_to_the_documents(rows):
    answerable = [r for r in rows if r["answerable"]]
    assert len(answerable) >= 45 and len(rows) - len(answerable) >= 5
    assert len({r["id"] for r in rows}) == len(rows)
    for r in answerable:
        pages = {p["p"]: p["text"] for p in rc.pages(rc.BY_KEY[r["doc"]])}
        pages_to_check = r.get("evidence_pages") or [r["expected_page"]]
        joined = " ".join(pages[p] for p in pages_to_check)
        assert ev.evidence_score(joined, r["evidence"]) >= ev.MATCH, f"{r['id']}: evidence not on page(s) {pages_to_check}"
        assert r["human_verified"] is False  # only a person may set this
        assert r["checked"] in ("text", "text+image")
        assert r["expected_answer"] and r["category"]
    for r in answerable:  # fines come from a news-based table, not the official text: never a checked number
        if r["source_type"] == "violation_table":
            assert r["numbers_checkable"] is False and r["unverified_source"] is True, r["id"]


def test_unanswerable_questions_use_terms_found_in_no_document(rows):
    corpus = for_search(" ".join(rc.text(d) for d in rc.DOCS))
    for r in rows:
        if not r["answerable"]:
            assert r["absent_terms"], r["id"]
            assert all(for_search(t) not in corpus for t in r["absent_terms"]), r["id"]


# ---- retrieval, citations, isolation (BM25 + persistent Chroma index) ---------------------------------------------------


def _measure(rows, scope_of):
    ans = [r for r in rows if r["answerable"]]
    rec5 = anyc = 0
    for r in ans:
        scope = scope_of(r)
        rank = ev.first_relevant_rank(rag.search(scope, r["question"], 10), r)
        rec5 += bool(rank and rank <= 5)
        res = rag.answer(scope, r["question"], 3)
        label = rc.BY_KEY[r["doc"]].label
        pages = set(r.get("evidence_pages") or [r["expected_page"]])
        anyc += any(c.ref.startswith(label) and ev.evidence_score(c.text, r["evidence"]) >= ev.MATCH and _page(c.ref) in pages for c in res.clauses)
    return rec5 / len(ans), anyc / len(ans)


def _page(ref):
    import re

    m = re.search(r"\(p\. (\d+)\)|p\. (\d+) ", ref)
    return int(m.group(1) or m.group(2)) if m else None


def test_recall_and_citations_per_issuer_scope(indexed, rows):
    recall5, cited = _measure(rows, lambda r: rc.BY_KEY[r["doc"]].scope)
    assert recall5 >= 0.85  # measured 0.90 (BM25 only), hybrid 0.90
    assert cited >= 0.65  # measured 0.74: a cited clause is the supporting clause, on the right page


def test_recall_and_citations_in_the_combined_scope(indexed, rows):
    recall5, cited = _measure(rows, lambda r: rc.COMBINED_SCOPE)
    assert recall5 >= 0.75  # measured 0.82
    assert cited >= 0.65  # measured 0.76


def test_unanswerable_questions_are_handed_over_to_staff(indexed, rows):
    asked = handed = 0
    for r in rows:
        if r["answerable"]:
            continue
        for scope in ("EVAL-THEEB", "EVAL-HERTZ", "EVAL-TGA", "EVAL-SAMA", "EVAL-LOGISTI"):
            res = rag.answer(scope, r["question"], 3)
            asked += 1
            handed += res.confidence < 0.5 or not res.clauses
    assert handed / asked >= 0.9  # measured 0.94; the misses are listed in docs/REAL_DOCUMENTS.md


def test_a_company_never_sees_another_companys_clauses(indexed):
    for scope, marker in (("EVAL-THEEB", "Hertz"), ("EVAL-HERTZ", "Theeb")):
        for q in ("ما مبلغ وديعة التأمين المعتمدة مسبقا على بطاقة الائتمان؟", "هل رسوم الإيجار بالدفع عبر فيزا وماستر كارد؟"):
            assert not [h for h in rag.search(scope, q, 8) if marker in h.clause["ref"]]
    with pytest.raises(rag.PolicyNotFound):
        rag.search("EVAL-NOPE", "x", 3)
    docs = store.load_clauses(rc.COMBINED_SCOPE)["documents"]
    assert set(docs) == {d.key for d in rc.DOCS}  # one citation label per document; none merged


def test_citation_refs_name_the_document_clause_and_page(indexed):
    hits = rag.search("EVAL-TGA", "ما الحد الأدنى لعمر المستأجر؟", 3)
    assert hits and all(h.clause["ref"].startswith(("TGA regulation", "Violations")) for h in hits)
    assert all("p." in h.clause["ref"] for h in hits)


@pytest.mark.skipif(real_embedding_model() is None, reason="embedding model not downloaded")
def test_hybrid_retrieval_is_not_worse_than_bm25(rows, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "index_dir", str(tmp_path / "hybrid"))
    monkeypatch.setattr(settings, "embedding_model", real_embedding_model())
    monkeypatch.setattr(settings, "llm_api_key", "")
    rag._corpora.clear()
    rag._synced.clear()
    vectors.reset_client()
    embeddings.set_embedder(None)
    try:
        rc.index_all(combined=False)
        recall5, cited = _measure(rows, lambda r: rc.BY_KEY[r["doc"]].scope)
        assert recall5 >= 0.85 and cited >= 0.7  # measured 0.90 and 0.84
    finally:
        embeddings.set_embedder(None)
        vectors.reset_client()
        rag._corpora.clear()
        rag._synced.clear()


def test_page_marker_is_used_between_pages():
    assert PAGE_BREAK in rc.text(rc.BY_KEY["theeb_tc"])

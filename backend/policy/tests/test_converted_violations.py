"""Converted TGA violation tables (docs/converted/*.md): format, original-page citations, scope isolation, retrieval.

The two tables are scanned images; docs/converted/ holds readable text versions written from the page images
(see docs/converted/CONVERSION_REPORT.md). These tests check that the files parse into one clause per violation, that
every citation names the page of the ORIGINAL PDF, and that the private-car and the apps tables never mix.
They skip when the converted files are not on this machine. Page numbers in SPOT_PAGES were read on the page images.
"""

import re
from pathlib import Path

import pytest

from app.config import settings
from app.core import converted, embeddings, rag, store, vectors
from app.core.segment import segment
from tests.conftest import real_embedding_model

DOCS = Path(__file__).resolve().parents[1] / "docs" / "converted"
PRIVATE = DOCS / "tga_violations_private_car.md"
APPS = DOCS / "tga_violations_apps.md"
pytestmark = pytest.mark.skipif(not (PRIVATE.is_file() and APPS.is_file()), reason="docs/converted/*.md not found")

SPEC = {  # file -> (violations, original PDF pages, citation label, scope used in these tests)
    "private": (PRIVATE, 94, 17, "TGA violations table (private car)", "REG-TGA-VIOL-PRIVATE"),
    "apps": (APPS, 76, 12, "TGA violations table (apps)", "REG-TGA-VIOL-APPS"),
}
SPOT_PAGES = {  # violation -> original PDF page, checked on the page images
    "private": {1: 1, 10: 2, 17: 4, 27: 5, 41: 8, 55: 10, 57: 11, 66: 12, 74: 14, 94: 17},
    "apps": {6: 2, 13: 3, 20: 4, 40: 7, 49: 8, 68: 11},
}


def _text(key: str) -> str:
    return SPEC[key][0].read_text(encoding="utf-8")


def _blocks(key: str) -> dict[int, str]:
    return {s.ordinal + 1: s.text for s in segment(_text(key))}


@pytest.mark.parametrize("key", SPEC)
def test_one_clause_per_violation_numbered_in_order(key):
    _, n, pages, _, _ = SPEC[key]
    segs = segment(_text(key))
    assert [s.number for s in segs] == [str(i) for i in range(1, n + 1)]
    assert all(1 <= s.page <= pages for s in segs)
    assert [s.page for s in segs] == sorted(s.page for s in segs)  # the table runs forward through the PDF
    assert {s.page for s in segs} == set(range(1, pages + 1))  # every original page holds at least one violation


@pytest.mark.parametrize("key", SPEC)
def test_each_clause_keeps_the_violation_and_its_penalty_together(key):
    for n, block in _blocks(key).items():
        assert block.startswith(f"# المخالفة رقم {n} ")
        for field in ("Violation reference", "Description", "Classification", "first offence, minimum, SAR", "Non-financial penalty", "Repetition 4+", "Source document", "Original PDF page"):
            assert field in block, (key, n, field)
        assert len(block) < 2200  # one violation per chunk, no oversized block
        assert "unverified" in block


@pytest.mark.parametrize("key", SPEC)
def test_citation_page_is_the_original_pdf_page_written_in_the_block(key):
    for s in segment(_text(key)):
        assert re.search(rf"Original PDF page\): {s.page}$", s.text)
    for n, page in SPOT_PAGES[key].items():
        assert segment(_text(key))[n - 1].page == page


@pytest.mark.parametrize("key", SPEC)
def test_header_names_the_source_and_is_never_indexed(key):
    meta = converted.header(_text(key))
    assert meta["label"] == SPEC[key][3] and int(meta["pages"]) == SPEC[key][2] and len(meta["pdf_sha256"]) == 64
    assert "NOT an official or updated regulation" in _text(key)
    assert not any("Citation rule" in s.text or "SHA-256" in s.text for s in segment(_text(key)))


def test_known_values_were_kept_as_printed():
    p = _blocks("private")
    assert "2,100" in p[1] and "16,800" in p[1] and "حجز المركبة لمدة (20) يوماً" in p[1]
    assert "20,800" in p[55] and "إلغاء الترخيص" in p[55] and "لا تنطبق الغرامة المالية من المرة الأولى" in p[55]
    assert "3,200" in p[57] and "إيقاف المركبة عن ممارسة النشاط لمدة (2) شهر" in p[57]
    assert "(31) شهر" in p[57] and "Requires manual verification" in p[57]  # printed that way; flagged, not corrected
    a = _blocks("apps")
    assert "100" in a[49] and "800" in a[49] and "300" in a[49]
    assert "Requires manual verification" in a[24]  # a single fine cell that spans several size columns


def test_format_errors_are_refused_not_guessed():
    text = _text("apps")
    with pytest.raises(converted.ConvertedFormatError):  # a block without its original page
        segment(re.sub(r"Original PDF page\): 1\n", "Original PDF page): \n", text, count=1))
    with pytest.raises(converted.ConvertedFormatError):  # numbers must run 1, 2, 3...
        segment(text.replace("# المخالفة رقم 2 (Violation 2)", "# المخالفة رقم 3 (Violation 3)", 1))


def test_ordinary_documents_are_not_affected():
    segs = segment("المادة 1: التأجير\nنص البند الأول.\n\fالمادة 2: الدفع\nنص البند الثاني.")
    assert [(s.number, s.page) for s in segs] == [("1", 1), ("2", 2)]


# ---- indexing and retrieval (BM25, persistent index in a temp folder) ----------------------------------------------


@pytest.fixture(scope="module")
def indexed(tmp_path_factory):
    mp = pytest.MonkeyPatch()
    mp.setattr(settings, "index_dir", str(tmp_path_factory.mktemp("conv_index")))
    mp.setattr(settings, "embedding_model", "")
    mp.setattr(settings, "llm_api_key", "")
    mp.setattr(settings, "mock", True)
    rag._corpora.clear()
    rag._synced.clear()
    vectors.reset_client()
    embeddings.set_embedder(None)
    for key, (path, _, _, label, scope) in SPEC.items():
        meta = converted.header(_text(key))
        rag.index_policy(scope, _text(key), doc_name=path.name, doc_type="violation_table", doc_id=meta["slug"].lower(), label=label)
    yield
    embeddings.set_embedder(None)
    vectors.reset_client()
    rag._corpora.clear()
    rag._synced.clear()
    mp.undo()


def _description(key: str, n: int) -> str:
    return re.search(r"Description\): (.*)", _blocks(key)[n]).group(1)


@pytest.mark.parametrize("key", SPEC)
def test_each_scope_holds_only_its_own_table(indexed, key):
    _, n, _, label, scope = SPEC[key]
    data = store.load_clauses(scope)
    assert len(data["clauses"]) == n and all(c["doc_type"] == "violation_table" for c in data["clauses"])
    assert all(c["ref"].startswith(label) for c in data["clauses"])
    other = next(k for k in SPEC if k != key)
    for q in (_description(other, 3), _description(other, 40)):
        assert not [h for h in rag.search(scope, q, 8) if h.clause["ref"].startswith(SPEC[other][3])]


@pytest.mark.parametrize("key", SPEC)
def test_a_violation_is_found_by_its_description_and_cited_with_the_original_page(indexed, key):
    _, n, _, label, scope = SPEC[key]
    top3 = top1 = 0
    for i in range(1, n + 1):
        hits = rag.search(scope, _description(key, i), 3)
        refs = [h.clause["ref"] for h in hits]
        top1 += bool(refs) and refs[0].startswith(f"{label} §{i} (p. ")
        top3 += any(r.startswith(f"{label} §{i} (p. ") for r in refs)
        mine = [h for h in hits if h.clause["clause_no"] == str(i)]
        if mine:  # the cited page is the page printed in the block, i.e. the original PDF page
            assert f"(p. {mine[0].clause['page']})" in mine[0].clause["ref"]
    assert top3 / n >= 0.97 and top1 / n >= 0.9  # measured (BM25): private 94/94 in the top 3 and 87/94 first, apps 76/76 and 76/76


def test_answer_quotes_the_fine_and_cites_the_violation_and_its_page(indexed):
    res = rag.answer(SPEC["private"][4], "كم غرامة عدم تزويد المستفيد بنسخة من العقد؟", 3)
    assert res.confidence >= 0.5 and res.clauses
    first = res.clauses[0]
    assert first.ref == "TGA violations table (private car) §33 (p. 6)"
    assert "عدم تزويد المستفيد بنسخة من العقد" in res.answer and "الغرامة المالية عند المخالفة الأولى" in res.answer
    assert "50" in res.answer and "400" in res.answer
    res = rag.answer(SPEC["apps"][4], "ما عقوبة ممارسة نشاط تأجير السيارات الخاصة عبر التطبيقات بترخيص منتهي؟", 3)
    assert res.clauses[0].ref.startswith("TGA violations table (apps) §3 (p. 1)")


QUESTIONS = [  # (table, question, violation number); the targets were read on the page images
    ("private", "ما غرامة تأجير سيارة بدون بطاقة تشغيل؟", 23),
    ("private", "ماذا يحدث إذا لم يتم تزويد المستفيد بنسخة من العقد؟", 33),
    ("private", "كم الغرامة على عدم توفير مقعد أمان للأطفال؟", 72),
    ("private", "ما عقوبة ممارسة نشاط التأجير بدون ترخيص؟", 2),
    ("private", "ما غرامة عدم إعادة المبالغ المحتجزة للمستفيد؟", 63),
    ("private", "ما العقوبة على تأجير سيارة بدون تغطية تأمينية؟", 75),
    ("private", "ما غرامة طلب وثائق إضافية من المستفيد غير الهوية ورخصة القيادة؟", 66),
    ("private", "ما غرامة عدم صيانة السيارة والاحتفاظ بسجل الصيانة؟", 79),
    ("apps", "ما العقوبة على تأجير سيارة عبر التطبيق ببطاقة تشغيل منتهية؟", 21),
    ("apps", "ما غرامة عدم وجود سياسة واضحة للأسعار؟", 44),
    ("apps", "ماذا لو لم يتم تجهيز السيارة بطفاية حريق وعجلة احتياطية؟", 73),
    ("apps", "ما غرامة عدم إنهاء العقد فور استلام السيارة؟", 53),
]


def _questions_hit(first: int | None = None):
    top1 = top3 = 0
    for key, q, n in QUESTIONS:
        nums = [h.clause["clause_no"] for h in rag.search(SPEC[key][4], q, 3)]
        top1 += nums[:1] == [str(n)]
        top3 += str(n) in nums
    return top1, top3


def test_natural_questions_find_the_violation_bm25(indexed):
    top1, top3 = _questions_hit()
    assert top3 >= 11 and top1 >= 9  # measured 12/12 in the top 3 and 10/12 first


def test_match_text_is_compact_but_the_cited_block_is_complete():
    block = segment(_text("apps"))[2].text
    match = store.search_text({"text": block, "context": ""})
    assert "ترخيص منتهي" in match and "Source document" not in match and "Repetition" not in match
    assert len(match) < 0.6 * len(block) and "Repetition 4+" in block


@pytest.mark.skipif(real_embedding_model() is None, reason="embedding model not downloaded")
def test_natural_questions_find_the_violation_hybrid(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "index_dir", str(tmp_path / "hybrid"))
    monkeypatch.setattr(settings, "embedding_model", real_embedding_model())
    monkeypatch.setattr(settings, "llm_api_key", "")
    rag._corpora.clear()
    rag._synced.clear()
    vectors.reset_client()
    embeddings.set_embedder(None)
    try:
        for key, (path, _, _, label, scope) in SPEC.items():
            rag.index_policy(scope, _text(key), doc_name=path.name, doc_type="violation_table", doc_id=converted.header(_text(key))["slug"].lower(), label=label)
        top1, top3 = _questions_hit()
        assert top3 >= 11 and top1 >= 9  # measured 12/12 and 11/12
    finally:
        embeddings.set_embedder(None)
        vectors.reset_client()
        rag._corpora.clear()
        rag._synced.clear()


def test_unrelated_question_is_handed_over_to_staff(indexed):
    res = rag.answer(SPEC["private"][4], "ما سعر تذكرة الطيران إلى جدة يوم الخميس؟", 3)
    assert res.confidence < 0.5 or not res.clauses

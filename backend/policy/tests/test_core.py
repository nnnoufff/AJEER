"""Chunking, BM25, hybrid retrieval, company isolation, citations and grounded answers.

Semantic retrieval here uses HashingEmbedder (a TEST stand-in, not a real model) so fusion and isolation are
tested without a model download. The same paths with the real multilingual model are in test_real.py.
"""

from importlib.util import find_spec

import pytest

from ajeer_contracts.common import Clause
from ajeer_contracts.policy import SearchResponse
from app.core import embeddings, llm, rag, store
from app.core.textnorm import PAGE_BREAK, numbers_in, tokenize
from tests.conftest import HashingEmbedder, sample

needs_chroma = pytest.mark.skipif(find_spec("chromadb") is None, reason="chromadb not installed (requirements-ml.txt)")

PRE_BOOKING = [  # (question, ref that must be cited first)
    ("كم نسبة التحمل؟", "Policy §4.2 (p. 2)"),
    ("وش المستندات المطلوبة عند الاستلام؟", "Policy §2.2 (p. 1)"),
    ("هل أقدر ألغي الحجز مجانًا؟", "Policy §3.1 (p. 1)"),
    ("وش نوع التأمين؟", "Policy §4.1 (p. 2)"),
    ("كم لازم يكون عمر المستأجر؟", "Policy §2.1 (p. 1)"),
    ("هل يسمح لشخص غير المستأجر يقود السيارة؟", "Policy §5.1 (p. 2)"),
]


@pytest.fixture
def two_companies(index_dir):
    rag.index_policy("CO-01", sample("sample_policy_ar.txt"))
    rag.index_policy("CO-02", sample("sample_policy_en.txt"))
    return index_dir


# ---------------------------------------------------------------- normalisation


def test_tokenize_normalises_arabic():
    assert tokenize("التأمين الشامل") == tokenize("التامين الشامل") == ["تامين", "شامل"]
    assert tokenize("٢٠٠٠ ريال") == ["2000", "ريال"]
    assert numbers_in("قدرها ٢٬٠٠٠ ريال و 30.5") == {2000.0, 30.5}


# ---------------------------------------------------------------- chunking


def test_chunk_policy_refs_and_pages():
    clauses = rag.chunk_policy(sample("sample_policy_ar.txt"))
    assert all(isinstance(c, Clause) for c in clauses)
    refs = [c.ref for c in clauses]
    assert "Policy §4.2 (p. 2)" in refs
    assert "Policy §6.3 (p. 3)" in refs  # clause on page 3
    assert not any(r == "Policy §4 (p. 2)" for r in refs)  # heading-only line folded into its sub-clauses
    c42 = next(c for c in clauses if c.ref == "Policy §4.2 (p. 2)")
    assert "2,000" in c42.text and "4.3" not in c42.text


def test_clause_continuing_on_next_page_keeps_its_number():
    text = "Article 1\n1.1 First rule.\n1.2 The renter must\n" + PAGE_BREAK + "return the car clean.\n1.3 Third rule."
    refs = [c.ref for c in rag.chunk_policy(text)]
    assert refs == ["Policy §1.1 (p. 1)", "Policy §1.2 (p. 1)", "Policy §1.2 (p. 2)", "Policy §1.3 (p. 2)"]


def test_list_items_do_not_become_clauses():
    text = "Article 3 Documents\n3.1 Bring the following:\n1. National ID\n2. Driving licence\n3.2 Next clause."
    clauses = rag.chunk_policy(text)
    assert [c.ref for c in clauses] == ["Policy §3.1 (p. 1)", "Policy §3.2 (p. 1)"]
    assert "Driving licence" in clauses[0].text


def test_unnumbered_text_gets_paragraph_refs():
    text = "Welcome to our rental terms.\n\n" + ("Cars must be returned with a full tank of fuel. " * 6)
    refs = [c.ref for c in rag.chunk_policy(text)]
    assert refs[0].startswith("Policy p. 1 ¶")


def test_long_clause_is_split_with_same_ref():
    text = "Article 1\n1.1 " + "The renter shall follow the rules of the road at all times. " * 60
    clauses = rag.chunk_policy(text)
    assert len(clauses) > 1 and {c.ref for c in clauses} == {"Policy §1.1 (p. 1)"}


# ---------------------------------------------------------------- BM25 retrieval


def test_bm25_retrieval_arabic(two_companies):
    got = rag.retrieve("CO-01", "كم نسبة التحمل في التأمين؟", 3)
    assert got[0].ref == "Policy §4.2 (p. 2)"


def test_bm25_retrieval_english(two_companies):
    got = rag.retrieve("CO-02", "late return fee per hour", 3)
    assert got[0].ref == "Policy §4.3 (p. 1)"


def test_unknown_company_has_no_policy(index_dir):
    with pytest.raises(rag.PolicyNotFound):
        rag.retrieve("CO-77", "deductible", 3)


# ---------------------------------------------------------------- company isolation


def test_company_isolation_bm25(two_companies):
    for company, other in (("CO-01", "CO-02"), ("CO-02", "CO-01")):
        own = {c["text"] for c in store.load_clauses(company)["clauses"]}
        foreign = {c["text"] for c in store.load_clauses(other)["clauses"]}
        for q in ("deductible", "نسبة التحمل", "cancel booking", "إلغاء الحجز", "late fee"):
            for c in rag.retrieve(company, q, 10):
                assert c.text in own and c.text not in foreign


@needs_chroma
def test_company_isolation_vectors(index_dir):
    embeddings.set_embedder(HashingEmbedder())
    rag.index_policy("CO-01", sample("sample_policy_ar.txt"))
    rag.index_policy("CO-02", sample("sample_policy_en.txt"))
    from app.core import vectors

    for company in ("CO-01", "CO-02"):
        own_ids = {c["id"] for c in store.load_clauses(company)["clauses"]}
        hits = vectors.query(company, "deductible SAR accident نسبة التحمل", 50)
        assert hits and {cid for cid, _ in hits} <= own_ids


@needs_chroma
def test_reupload_replaces_the_company_policy(index_dir):
    embeddings.set_embedder(HashingEmbedder())
    rag.index_policy("CO-01", sample("sample_policy_ar.txt"))
    rag.index_policy("CO-01", sample("sample_policy_en.txt"))
    data = store.load_clauses("CO-01")
    assert all("2,000" not in c["text"] for c in data["clauses"])
    from app.core import vectors

    assert set(vectors.ids_for("CO-01")) == {c["id"] for c in data["clauses"]}


def test_other_document_types_are_kept_apart(index_dir):
    rag.index_policy("CO-01", sample("sample_policy_ar.txt"))
    rag.index_policy("CO-01", "Article 1\n1.1 Compulsory insurance covers third-party liability.", doc_type="compulsory_insurance")
    refs = [c.ref for c in rag.retrieve("CO-01", "compulsory insurance third-party liability", 3)]
    assert refs[0] == "Compulsory insurance policy §1.1 (p. 1)"
    assert len(store.load_clauses("CO-01")["documents"]) == 2
    with pytest.raises(ValueError):
        rag.index_policy("CO-01", "x", doc_type="unknown_type")


# ---------------------------------------------------------------- hybrid ranking


@needs_chroma
def test_hybrid_uses_both_rankings(index_dir):
    embeddings.set_embedder(HashingEmbedder())
    rag.index_policy("CO-01", sample("sample_policy_ar.txt"))
    hits = rag.search("CO-01", "كم نسبة التحمل؟", 3)
    assert hits[0].clause["ref"] == "Policy §4.2 (p. 2)"
    assert hits[0].ranks.get("bm25") and hits[0].ranks.get("semantic")
    for h in hits:  # RRF score is the sum of 1/(60 + rank) over the lists the clause appears in
        expected = sum(1 / (rag.RRF_K + r) for r in h.ranks.values())
        assert h.rrf == pytest.approx(expected)


@needs_chroma
def test_vectors_backfilled_when_semantic_enabled_later(index_dir):
    rag.index_policy("CO-01", sample("sample_policy_ar.txt"))  # BM25 only
    embeddings.set_embedder(HashingEmbedder())
    hits = rag.search("CO-01", "نسبة التحمل", 3)
    assert any(h.semantic is not None for h in hits)


# ---------------------------------------------------------------- answers + citations


@pytest.mark.parametrize(("question", "ref"), PRE_BOOKING)
def test_pre_booking_questions_cite_the_right_clause(two_companies, question, ref):
    res = rag.answer("CO-01", question, 3)
    assert res.confidence >= 0.5
    assert res.clauses[0].ref == ref
    assert ref in res.answer


def test_citations_are_real_clauses_of_the_company(two_companies):
    own = {(c["ref"], c["text"]) for c in store.load_clauses("CO-01")["clauses"]}
    for q, _ in PRE_BOOKING:
        res = rag.answer("CO-01", q, 3)
        for c in res.clauses:
            assert (c.ref, c.text) in own
        quote = res.answer.split("«", 1)[1].rstrip("»")
        assert quote.rstrip(" …") in res.clauses[0].text  # the answer quotes the cited clause verbatim


@pytest.mark.parametrize("question", ["هل عندكم واي فاي في السيارة؟", "Do you sell car insurance for boats?", "متى يفتح الفرع؟"])
def test_low_confidence_when_policy_does_not_say(two_companies, question):
    res = rag.answer("CO-01", question, 3)
    assert res.confidence < 0.5 and res.clauses == []
    SearchResponse.model_validate(res.model_dump())


def test_english_question_gets_english_answer(two_companies):
    res = rag.answer("CO-02", "What is the deductible?", 3)
    assert res.answer.startswith("According to Policy §2.2 (p. 1)")
    assert "1,500" in res.answer


# ---------------------------------------------------------------- LLM grounding checks (no API call)


def test_validate_answer_blocks_invented_or_computed_amounts():
    cited = [{"ref": "Policy §4.2 (p. 2)", "text": "نسبة التحمل 2,000 ريال عن كل حادث."}]
    assert rag.validate_answer("نسبة التحمل 2,000 ريال لكل حادث.", cited) is None
    assert "numbers" in rag.validate_answer("نسبة التحمل 2,500 ريال.", cited)
    assert "numbers" in rag.validate_answer("لحادثين تدفع 4000 ريال.", cited)
    assert "no clause" in rag.validate_answer("2,000", [])


def test_validate_answer_blocks_wrong_insurance_type():
    cited = [{"ref": "Policy §4.1 (p. 2)", "text": "نوع التأمين: ضد الغير."}]
    assert rag.validate_answer("تأمينك ضد الغير.", cited) is None
    assert "comprehensive" in rag.validate_answer("تأمينك شامل.", cited)


def test_llm_answer_used_only_when_grounded(two_companies, monkeypatch):
    monkeypatch.setattr(llm, "enabled", lambda: True)
    data = store.load_clauses("CO-01")
    c42 = next(c for c in data["clauses"] if c["ref"] == "Policy §4.2 (p. 2)")

    monkeypatch.setattr(llm, "grounded_answer", lambda q, cl: {"supported": True, "answer": "نسبة التحمل 2,000 ريال لكل حادث تتسبب فيه.", "cited": [c42["id"]]})
    res = rag.answer("CO-01", "كم نسبة التحمل؟", 3)
    assert res.answer.startswith("نسبة التحمل") and [c.ref for c in res.clauses] == [c42["ref"]]

    monkeypatch.setattr(llm, "grounded_answer", lambda q, cl: {"supported": True, "answer": "نسبة التحمل 3,000 ريال.", "cited": [c42["id"]]})
    res = rag.answer("CO-01", "كم نسبة التحمل؟", 3)
    assert res.answer.startswith("حسب Policy §4.2")  # invented amount rejected -> extractive quote

    monkeypatch.setattr(llm, "grounded_answer", lambda q, cl: {"supported": True, "answer": "2,000 ريال.", "cited": ["CO-02:P-X:0001"]})
    res = rag.answer("CO-01", "كم نسبة التحمل؟", 3)
    assert res.answer.startswith("حسب Policy §4.2")  # citation of a clause that was not retrieved -> rejected

    monkeypatch.setattr(llm, "grounded_answer", lambda q, cl: {"supported": False, "answer": "", "cited": []})
    assert rag.answer("CO-01", "كم نسبة التحمل؟", 3).clauses == []

    monkeypatch.setattr(llm, "grounded_answer", lambda q, cl: None)  # API down -> extractive answer
    assert rag.answer("CO-01", "كم نسبة التحمل؟", 3).answer.startswith("حسب Policy §4.2")


# ---------------------------------------------------------------- ingestion script


def test_ingest_script_indexes_and_saves_terms(index_dir, tmp_path, monkeypatch, capsys):
    import importlib.util
    import sys
    from pathlib import Path

    from app.core import extract

    spec = importlib.util.spec_from_file_location("ingest", Path(__file__).parents[1] / "scripts" / "ingest.py")
    ingest = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ingest)
    doc = tmp_path / "terms.txt"
    doc.write_text(sample("sample_policy_ar.txt"), encoding="utf-8")
    argv = ["ingest", "--company-id", "CO-01", "--doc-type", "company_policy", "--dump-text", str(tmp_path / "out"), str(doc)]
    monkeypatch.setattr(sys, "argv", argv)
    assert ingest.main() == 0
    assert extract.load_terms("CO-01").deductible_sar == 2000
    assert extract.load_evidence("CO-01")["deductible_sar"]["ref"] == "Policy §4.2 (p. 2)"
    assert "===== page 3" in (tmp_path / "out" / "terms.pages.txt").read_text(encoding="utf-8")
    assert rag.retrieve("CO-01", "نسبة التحمل", 1)[0].ref == "Policy §4.2 (p. 2)"


def test_long_clause_parts_keep_who_they_bind():
    """A long article is split into parts; a later part is a list item, so it repeats the article's opening
    (otherwise "تحمل تكاليف قطع الغيار" reads as a renter's cost when the article binds the office)."""
    from app.core.segment import MAX_CHARS, segment

    items = "\n".join(f"التزام رقم {i} على مقدم الخدمة تجاه المستفيد في كل عقد تأجير." for i in range(60))
    text = f"المادة الأربعون:\nيلتزم مقدم الخدمة بالآتي:\n{items}\nتحمل تكاليف قطع الغيار الاستهلاكية."
    parts = [s for s in segment(text) if s.number == "40"]
    assert len(parts) > 1 and len(text) > MAX_CHARS
    assert parts[0].text.startswith("المادة الأربعون:")
    for later in parts[1:]:
        assert later.text.startswith("المادة الأربعون: يلتزم مقدم الخدمة بالآتي: … ")

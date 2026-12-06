"""Real processing end to end: real multilingual embeddings + persistent Chroma + Tesseract.

Skipped unless the embedding model (EMBEDDING_MODEL, default intfloat/multilingual-e5-base) is already
downloaded. Run:  EMBEDDING_MODEL=intfloat/multilingual-e5-base pytest -m real
"""

import pytest

from app.config import settings
from app.core import embeddings, extract, ocr, rag, store, vectors
from tests.conftest import real_embedding_model, sample, tesseract_ready

MODEL = real_embedding_model()
pytestmark = [pytest.mark.real, pytest.mark.skipif(MODEL is None, reason="embedding model not downloaded")]


@pytest.fixture
def semantic(index_dir, monkeypatch):
    monkeypatch.setattr(settings, "embedding_model", MODEL)
    rag.index_policy("CO-01", sample("sample_policy_ar.txt"))
    rag.index_policy("CO-02", sample("sample_policy_en.txt"))
    return index_dir


def test_real_model_is_used(semantic):
    emb = embeddings.get_embedder()
    assert isinstance(emb, embeddings.SentenceTransformerEmbedder) and emb.name == MODEL
    assert len(emb.embed_query("test")) >= 384


def test_cross_lingual_question_finds_arabic_clause(semantic):
    hits = rag.search("CO-01", "What is the deductible for an accident?", 3)
    assert hits[0].clause["ref"] == "Policy §4.2 (p. 2)"
    assert hits[0].semantic is not None and "bm25" not in hits[0].ranks  # found by meaning, not by words
    res = rag.answer("CO-01", "What is the deductible for an accident?", 3)
    # meaning-only match without an LLM: the right clause, but not confirmed -> low confidence (staff)
    assert res.clauses[0].ref == "Policy §4.2 (p. 2)" and res.confidence == rag.SEMANTIC_ONLY_CONFIDENCE


def test_cross_lingual_answer_confirmed_by_llm(semantic, monkeypatch):
    from app.core import llm

    c42 = next(c for c in store.load_clauses("CO-01")["clauses"] if c["ref"] == "Policy §4.2 (p. 2)")
    seen = {}

    def fake(question, clauses):  # stands in for the API call; checks what the LLM would receive
        seen["ids"] = [c["id"] for c in clauses]
        return {"supported": True, "answer": "The deductible is SAR 2,000 per at-fault accident.", "cited": [c42["id"]]}

    monkeypatch.setattr(llm, "enabled", lambda: True)
    monkeypatch.setattr(llm, "grounded_answer", fake)
    res = rag.answer("CO-01", "What is the deductible for an accident?", 3)
    assert c42["id"] in seen["ids"]
    assert [c.ref for c in res.clauses] == ["Policy §4.2 (p. 2)"] and res.confidence >= 0.5


def test_paraphrase_without_shared_words(semantic):
    res = rag.answer("CO-01", "كم العمر المسموح للسائق؟", 3)
    assert res.clauses and res.clauses[0].ref == "Policy §2.1 (p. 1)"


def test_unrelated_question_stays_low_confidence(semantic):
    for q in ("هل عندكم واي فاي في السيارة؟", "What time does the branch open?"):
        res = rag.answer("CO-01", q, 3)
        assert res.confidence < 0.5, (q, res)
        assert res.clauses == [] or res.confidence == rag.SEMANTIC_ONLY_CONFIDENCE


def test_chroma_isolation_and_persistence(semantic):
    vectors.reset_client()  # reopen from disk
    for company in ("CO-01", "CO-02"):
        own = {c["id"] for c in store.load_clauses(company)["clauses"]}
        got = vectors.query(company, "deductible نسبة التحمل", 100)
        assert got and {cid for cid, _ in got} <= own
    assert (semantic / "chroma").exists()


@pytest.mark.skipif(not tesseract_ready(), reason="Tesseract with ara+eng is not installed")
def test_scanned_arabic_policy_end_to_end(semantic):
    from tests.test_ocr import arabic_page_png, scanned_pdf

    page = "المادة 4: التأمين. نوع التأمين: شامل. يتحمل المستأجر نسبة التحمل وقدرها 2,000 ريال عن كل حادث."
    text = ocr.extract_text(scanned_pdf([arabic_page_png(page)]), "scan.pdf")
    terms = extract.extract_terms("CO-05", text)
    assert terms.insurance_type.value == "comprehensive" and terms.deductible_sar == 2000
    rag.index_policy("CO-05", text)
    assert "2,000" in rag.retrieve("CO-05", "How much is the deductible?", 1)[0].text
    res = rag.answer("CO-05", "كم نسبة التحمل؟", 3)
    assert res.confidence >= 0.5 and "2,000" in res.answer

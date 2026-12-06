"""API compatibility. Mock mode (CI) checks the contract shapes; real mode runs the whole pipeline on a sample."""

from fastapi.testclient import TestClient

from ajeer_contracts.policy import PolicyTerms, SearchRequest, SearchResponse, UploadPolicyResponse
from app.main import app
from tests.conftest import sample

client = TestClient(app)


# ---------------------------------------------------------------- mock mode (unchanged contract checks)


def test_upload():
    r = client.post("/policies", data={"company_id": "CO-01"}, files={"file": ("p.pdf", b"x", "application/pdf")})
    assert r.status_code == 200
    UploadPolicyResponse.model_validate(r.json())


def test_terms_per_office():
    for company_id in ("CO-01", "CO-02", "CO-03"):
        r = client.get(f"/terms/{company_id}")
        assert r.status_code == 200
        assert PolicyTerms.model_validate(r.json()).company_id == company_id


def test_search():
    r = client.post("/search", json={"company_id": "CO-01", "question": "Can I extend?"})
    assert r.status_code == 200
    SearchResponse.model_validate(r.json())


# ---------------------------------------------------------------- real mode (MOCK=false, sample text policy)


def _upload(company_id="CO-01", name="policy.txt", body=None):
    body = body if body is not None else sample("sample_policy_ar.txt").encode()
    return client.post("/policies", data={"company_id": company_id}, files={"file": (name, body, "text/plain")})


def test_real_upload_terms_search_roundtrip(real_mode):
    r = _upload()
    assert r.status_code == 200, r.text
    up = UploadPolicyResponse.model_validate(r.json())
    assert up.company_id == "CO-01" and up.policy_id.startswith("P-")
    assert up.terms.deductible_sar == 2000 and up.terms.insurance_type.value == "comprehensive"

    r = client.get("/terms/CO-01")
    assert r.status_code == 200
    assert PolicyTerms.model_validate(r.json()) == up.terms

    req = SearchRequest(company_id="CO-01", question="كم نسبة التحمل؟", top_k=3)
    r = client.post("/search", json=req.model_dump())
    assert r.status_code == 200
    res = SearchResponse.model_validate(r.json())
    assert res.clauses and res.clauses[0].ref == "Policy §4.2 (p. 2)" and res.confidence >= 0.5


def test_real_search_default_top_k_and_low_confidence(real_mode):
    _upload()
    r = client.post("/search", json={"company_id": "CO-01", "question": "هل عندكم واي فاي؟"})
    res = SearchResponse.model_validate(r.json())
    assert res.clauses == [] and res.confidence < 0.5


def test_real_company_isolation_over_http(real_mode):
    _upload("CO-01")
    _upload("CO-02", body=sample("sample_policy_en.txt").encode())
    r = client.post("/search", json={"company_id": "CO-02", "question": "deductible"})
    res = SearchResponse.model_validate(r.json())
    assert "1,500" in res.answer and all("2,000" not in c.text for c in res.clauses)
    assert client.get("/terms/CO-02").json()["deductible_sar"] == 1500


def test_real_errors_are_explicit(real_mode):
    def code(r):
        return r.status_code, r.json()["detail"]["code"]

    assert code(client.get("/terms/CO-99")) == (404, "terms_not_found")
    assert code(client.post("/search", json={"company_id": "CO-99", "question": "x"})) == (404, "policy_not_found")
    assert code(client.get("/terms/bad id")) == (422, "invalid_company_id")
    assert code(_upload(name="p.docx", body=b"hello")) == (415, "unsupported_file")
    assert code(_upload(body=b"")) == (422, "empty_file")
    assert code(_upload(body=b"The renter must be 21.")) == (422, "insurance_type_not_found")
    assert code(client.post("/search", json={"company_id": "CO-01", "question": "  "})) == (422, "empty_question")


def test_health(real_mode):
    body = client.get("/health").json()
    assert body["service"] == "policy" and body["mock"] is False
    assert body["retrieval"] in ("bm25", "hybrid") and "ocr" in body

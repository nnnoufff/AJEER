# Policy service: integration note for Members 3 and 4

The API and models are unchanged (`contracts/ajeer_contracts/policy.py`). Run with `POLICY_MOCK=false` to use
the real service; with `MOCK=true` it still returns the fixtures.

## For Member 4 (gateway, compose, frontend config)

**Calls** (`app/clients.py`): `GET {POLICY_URL}/terms/{company_id}` → `PolicyTerms`;
`POST {POLICY_URL}/search` with `SearchRequest` → `SearchResponse`.

**Errors** are `{"detail": {"code", "message"}}`. The gateway should handle:
- `404 policy_not_found` / `terms_not_found`: the company has no policy yet → `needs_staff=True`.
- `503 embeddings_unavailable` / `ocr_unavailable`: service not ready → retry later or `needs_staff=True`.

**Confidence**: `< 0.5` means "do not rely on it" → `needs_staff=True`. `0.3` with clauses = closest clauses by
meaning only, not confirmed; `0.15` with no clauses = nothing found. `≥ 0.5` always has at least one clause, and the
answer is either a verbatim quote of the first clause or an LLM answer checked against the cited clauses.
Clause refs look like `Policy §4.2 (p. 3)`.

**Timeouts**: search takes well under a second with BM25, a bit more with embeddings, up to ~90 s with the
LLM. Upload of a scanned PDF can take a minute or more (OCR at 200 dpi): use a long timeout for `/policies`.

**Changes requested (your files, your call):**
1. `docker-compose.yml`, service `policy`: add `LLM_MODEL: ${LLM_MODEL:-}` (only `LLM_API_KEY` is passed today).
   Optional: `EMBEDDING_MODEL: ${POLICY_EMBEDDING_MODEL:-intfloat/multilingual-e5-base}` to override the Dockerfile default.
2. `.env.example`: document `POLICY_EMBEDDING_MODEL=` (optional) and that `POLICY_MOCK=false` needs ~1.1 GB of
   model download on first start (cached in `./data/hf_cache`).
3. `frontend/src/mocks/handlers.js`: optional error fixtures (e.g. a 422 `insurance_type_not_found`) if you want
   the upload error state visible in mock mode. Not required.
4. Rental document archive: see [RENTAL_DOCUMENTS_PROPOSAL.md](RENTAL_DOCUMENTS_PROPOSAL.md).

**Environment variables used by the policy service**: `MOCK`, `POLICY_INDEX_DIR`, `EMBEDDING_MODEL`,
`EMBEDDING_DEVICE`, `HF_HOME`, `TESSERACT_CMD`, `TESSDATA_PREFIX`, `OCR_LANGS`, `OCR_DPI`, `PDF_TEXT_LAYER`,
`POLICY_MAX_UPLOAD_MB`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_EFFORT`, `POLICY_MIN_TERM_COVERAGE`,
`POLICY_MIN_SEMANTIC_SCORE`. Defaults are in the README; only `LLM_API_KEY` (optional) and `LLM_MODEL` need to come
from compose.

## For Member 3 (decision rules read `PolicyTerms`)

- Every numeric field can be `null` = **not stated in the document** (never guessed, never defaulted). Your rules
  need a defined behaviour for `null` (e.g. `deductible_sar=null` → `needs_staff`).
- `exclusions` vocabulary: `unlisted_driver`, `driving_outside_ksa`, `off_road_use`, `drunk_driving`, `racing`,
  `commercial_use`. Only codes stated in an exclusion context ("not covered", "لا يشمل التأمين", ...) are listed.
  Please confirm this list or tell me which codes your rules need.
- `insurance_type` is required by the contract. When a document does not state it unambiguously, the upload fails
  with `422 insurance_type_not_found` rather than assuming `third_party`.

**Decision needed (contract change, all four members):** make `insurance_type` optional
(`InsuranceType | None = None`) or add `InsuranceType.unknown`, so a policy that does not state the type can still be
uploaded and searched. Member 3 would then treat unknown as "staff review". Until agreed, nothing changes.

**Decision needed (Member 3):** should `deductible_sar` be per accident (current reading of "per accident" clauses)?
Clauses with several deductibles (by car class) are reported as unknown today.

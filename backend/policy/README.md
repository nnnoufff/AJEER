# Policy service (Member 2)

Reads a rental company's policy (PDF, scan, photo or text, Arabic and English), extracts the fixed `PolicyTerms`,
indexes the clauses, and answers questions with cited clauses. One policy per **company** (`company_id`, e.g.
`CO-01`), shared by all its branches.

Contracts: `contracts/ajeer_contracts/policy.py` (unchanged). Integration note for Members 3 and 4:
[docs/INTEGRATION_NOTE.md](docs/INTEGRATION_NOTE.md). Rental document archive proposal:
[docs/RENTAL_DOCUMENTS_PROPOSAL.md](docs/RENTAL_DOCUMENTS_PROPOSAL.md).

## Setup

### Docker (recommended)
`backend/policy/Dockerfile` installs Tesseract with Arabic + English, the base and ML requirements (CPU torch), and
sets `EMBEDDING_MODEL=intfloat/multilingual-e5-base`, `HF_HOME=/data/hf_cache`, `POLICY_INDEX_DIR=/data/policy_index`.
Run with `POLICY_MOCK=false` in `.env`. The first start downloads the model (~1.1 GB) into `./data/hf_cache`;
`/health` shows `embedding_ready: true` when it is loaded.

### Local (Linux / macOS)
```bash
sudo apt install tesseract-ocr tesseract-ocr-ara tesseract-ocr-eng   # macOS: brew install tesseract tesseract-lang
pip install -e contracts -r backend/policy/requirements.txt
pip install --extra-index-url https://download.pytorch.org/whl/cpu -r backend/policy/requirements-ml.txt   # semantic search
cd backend/policy
export MOCK=false POLICY_INDEX_DIR=../../data/policy_index EMBEDDING_MODEL=intfloat/multilingual-e5-base
uvicorn app.main:app --reload --port 8002
```

### Local (Windows)
1. Tesseract: `winget install UB-Mannheim.TesseractOCR` (installs to `C:\Program Files\Tesseract-OCR`, English only).
2. Arabic data: download `ara.traineddata` from <https://github.com/tesseract-ocr/tessdata_best> into a folder with
   `eng.traineddata` and `osd.traineddata` (e.g. `%LOCALAPPDATA%\tessdata`).
3. `set TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe` and `set TESSDATA_PREFIX=%LOCALAPPDATA%\tessdata`.
4. Same pip commands as above, in a venv.

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `MOCK` | `true` | `true` = return fixtures (CI, frontend dev) |
| `POLICY_INDEX_DIR` | `/data/policy_index` | terms, clause store and Chroma index |
| `EMBEDDING_MODEL` | empty (Docker: `intfloat/multilingual-e5-base`) | empty = BM25 only. If set and it cannot load → `503 embeddings_unavailable` (no silent fallback) |
| `EMBEDDING_DEVICE` | `cpu` | |
| `HF_HOME` | HF default (Docker: `/data/hf_cache`) | model cache |
| `TESSERACT_CMD` | empty (PATH) | path to `tesseract` |
| `TESSDATA_PREFIX` | Tesseract default | folder with `ara`/`eng` traineddata |
| `OCR_LANGS` | `ara+eng` | |
| `OCR_DPI` | `200` | render resolution for scanned PDF pages (200 read the real TGA scans better than 300: fewer dropped headings) |
| `PDF_TEXT_LAYER` | `auto` | `auto`: use the PDF text layer unless missing, broken, or shaped (visual-order) Arabic → OCR; `trust`; `ocr` |
| `POLICY_MAX_UPLOAD_MB` | `25` | |
| `LLM_API_KEY` | empty | Anthropic API key. Empty = extractive answers (quote the clause) |
| `LLM_MODEL` | `claude-opus-5-5` | |
| `LLM_EFFORT` | `medium` | `low`…`max` |
| `POLICY_MIN_TERM_COVERAGE` | `0.34` | lexical evidence threshold (see below) |
| `POLICY_MIN_SEMANTIC_SCORE` | `0.77` | floor for "closest by meaning" candidates |

## API

| Endpoint | Request | Response |
|---|---|---|
| `POST /policies` | multipart `company_id`, `file` | `UploadPolicyResponse` |
| `GET /terms/{company_id}` | — | `PolicyTerms` |
| `POST /search` | `SearchRequest` `{company_id, question, top_k=3}` | `SearchResponse` |
| `GET /health` | — | `{service, mock, retrieval, embedding_model, embedding_ready, llm, ocr}` (extra fields only when `MOCK=false`) |

Examples below are real responses (`MOCK=false`, BM25, the sample policy `tests/samples/sample_policy_ar.txt`).

```bash
curl -F company_id=CO-01 -F file=@policy.pdf http://localhost:8002/policies
```
```json
{"policy_id": "P-516F4C5BD6", "company_id": "CO-01", "terms": {"company_id": "CO-01", "insurance_type": "comprehensive",
 "deductible_sar": 2000.0, "daily_rate_sar": 180.0, "min_driver_age": 21, "additional_drivers_allowed": false,
 "extension_notice_hours": 24, "late_fee_per_hour_sar": 30.0, "early_return_refund": false,
 "exclusions": ["unlisted_driver", "driving_outside_ksa", "off_road_use"],
 "clauses": [{"ref": "Policy §2.1 (p. 1)", "text": "2.1 يجب ألا يقل عمر المستأجر عن 21 سنة."}, "..."]}}
```
```bash
curl -X POST http://localhost:8002/search -H 'Content-Type: application/json' \
     -d '{"company_id": "CO-01", "question": "كم نسبة التحمل؟", "top_k": 3}'
```
```json
{"answer": "حسب Policy §4.2 (p. 2): «4.2 يتحمل المستأجر نسبة التحمل وقدرها 2,000 ريال عن كل حادث يكون فيه متسببًا.»",
 "clauses": [{"ref": "Policy §4.2 (p. 2)", "text": "4.2 يتحمل المستأجر نسبة التحمل وقدرها 2,000 ريال عن كل حادث يكون فيه متسببًا."}],
 "confidence": 0.85}
```
Not in the policy (`"هل عندكم واي فاي؟"`):
```json
{"answer": "ما لقيت بندًا في سياسة الشركة يجاوب على هذا السؤال. تواصل مع موظف الفرع للتأكد.", "clauses": [], "confidence": 0.15}
```

### Errors
`{"detail": {"code": "...", "message": "..."}}`

| Status | Code | When |
|---|---|---|
| 404 | `terms_not_found` / `policy_not_found` | no policy uploaded for this company |
| 413 | `file_too_large` | > `POLICY_MAX_UPLOAD_MB` |
| 415 | `unsupported_file` | not PDF / image / .txt / .md |
| 422 | `invalid_company_id`, `empty_file`, `invalid_pdf`, `invalid_image`, `invalid_text`, `encrypted_pdf`, `no_text`, `ocr_failed`, `empty_question` | |
| 422 | `insurance_type_not_found` | the document does not state comprehensive vs third party unambiguously (see below) |
| 503 | `ocr_unavailable`, `ocr_language_missing` | scanned page but Tesseract / Arabic data missing |
| 503 | `embeddings_unavailable` | `EMBEDDING_MODEL` set but the model or Chroma cannot load |

## How it works

**OCR** (`app/core/ocr.py`): PyMuPDF text layer per page; a page goes to Tesseract (`ara+eng`, 200 dpi) when its
text layer is missing, broken (`(cid:..)`, private-use glyphs) or made of Arabic presentation forms (those come out
in visual order with mis-mapped letters). A nearly empty OCR result is retried at half scale (Tesseract misses
very large glyphs). Pages are joined with `\f`, so page numbers survive into citations.

**Extraction** (`app/core/extract.py`): deterministic Arabic + English rules per field. A value is kept only if a
sentence states it (amounts need a currency, percentages are not amounts); two different values → unknown. The
supporting clauses go into `PolicyTerms.clauses`; field → `{value, ref, quote}` is saved in
`terms/<company_id>.evidence.json`.

**Clauses** (`app/core/segment.py`): headings `المادة 5`, `البند 4.2`, `Article 5`, `4.2`; a bare number starts a
clause only if it follows the current one (otherwise it is a list item); a heading line alone becomes search
context of its sub-clauses. Citation format: `Policy §4.2 (p. 3)` (`Policy p. 2 ¶1` for unnumbered text).

**Retrieval** (`app/core/rag.py`), always filtered by `company_id` (JSON clause store per company; Chroma `where`
filter plus a re-check of every result's metadata):
1. BM25 Okapi over normalised Arabic tokens (no diacritics/tatweel, unified alef/ya/ta marbuta, Arabic digits →
   ASCII, light prefix stripping), query words expanded to corpus words sharing a 4+ letter prefix.
2. Cosine similarity of `intfloat/multilingual-e5-base` embeddings in persistent Chroma.
3. Reciprocal Rank Fusion: `score = Σ 1/(60 + rank)` over both lists.

**Answers**: lexical evidence = IDF-weighted share of the question's words found in the clause ≥ 0.34 → the clause
is quoted verbatim (confidence 0.62–0.85). With `LLM_API_KEY`, the LLM writes the answer from the retrieved
clauses only; it is accepted only if every cited id was retrieved, every number in it appears in the cited clauses,
and any insurance type it names is in them (else the quote is used). Meaning-only matches (e.g. English question,
Arabic clause) are never confirmed by similarity: on e5-base, relevant and unrelated clauses score 0.77–0.86 vs
0.73–0.79. With the LLM they can be confirmed (0.6); without it they come back as "closest clauses" with
confidence 0.3. Nothing relevant → no clauses, 0.15. **Below 0.5 = hand over to staff.**

**Document types**: `company_policy` (POST /policies; terms come from it), `comprehensive_insurance`,
`compulsory_insurance`, `tga_regulation`. A company holds one document per type; a new upload replaces it. A
regulation is never stored as a company's policy: index it under its own scope id (e.g. `REG-TGA`) with
`scripts/ingest.py`.

## Real documents and evaluation

Put originals in `data/raw/policy/<company_id>/<doc_type>/` (git-ignored, never commit them), then:
```bash
python scripts/ingest.py --company-id CO-01 --doc-type company_policy --dump-text ../../data/processed/policy ../../data/raw/policy/CO-01/company_policy/terms.pdf
python scripts/eval.py --show-all
```
`tests/eval_questions.jsonl` holds 50 questions (deductible, cancellation, documents, insurance, driver, payment,
in-rental, and 7 probes that are likely not in a policy). **None is verified yet**: `expected_answer`,
`expected_clause` and `expected_page` stay `null` until someone checks them against the original document and sets
`verified: true` and `source_document`. `scripts/eval.py` only scores verified rows.

**The nine real Saudi documents** (regulations, SAMA insurance rules, Theeb/Hertz terms, a Logisti contract, violation tables) are
inventoried, validated and evaluated in [docs/REAL_DOCUMENTS.md](docs/REAL_DOCUMENTS.md). They are found by SHA-256 under
`data/raw/policy` (override: `POLICY_RAW_DIR`):
```bash
python scripts/validate_real.py --index    # per-document report: pages, OCR, clauses, term extraction, isolation
python scripts/eval_real.py --show-misses  # Recall@k / MRR / citations on tests/eval_real.jsonl (57 questions anchored to the documents)
pytest -m real tests/test_real_documents.py
```
`tests/eval_real.jsonl` rows are anchored to text found in the documents but none is `human_verified` yet.

**The two TGA violation tables** are scanned images that OCR cannot read cell by cell. `docs/converted/` holds readable
text versions, one block per violation, written from the page images (method, counts, uncertain entries:
[docs/converted/CONVERSION_REPORT.md](docs/converted/CONVERSION_REPORT.md)). They are indexed one table per scope, so the
private-car and the apps violations never mix, and each citation names the violation number and the page of the
original PDF (`... §12 (p. 4)`):
```bash
python scripts/ingest.py --company-id REG-TGA-VIOL-PRIVATE --doc-type violation_table docs/converted/tga_violations_private_car.md
python scripts/ingest.py --company-id REG-TGA-VIOL-APPS    --doc-type violation_table docs/converted/tga_violations_apps.md
```
They are not an official or updated regulation, and their fines are unverified (see the report).

## Tests
```bash
MOCK=true pytest -q            # everything; `real` tests skip without Tesseract/ara or the downloaded model
pytest -q -m real              # OCR + real embeddings + Chroma only
```
`HashingEmbedder` in `tests/conftest.py` is a test stand-in, not a model: it only checks fusion and isolation.

## Known limits
- Real documents were processed in a first validation (docs/REAL_DOCUMENTS.md): Recall@5 is 90 % for one issuer's documents, the first cited clause is right in 58 %. The eval rows are not yet human-verified.
- Tesseract drops the leading digit of RTL clause numbers like `4.2` in scanned Arabic; segmentation then falls
  back to the article number (coarser citation, not a wrong one). On the real scans some numbered items still show
  a shifted number; the page is right.
- Extraction rules do not read Arabic number words (`أربع وعشرون ساعة`) or tables.
- `insurance_type` is required by the contract, so a document that does not state it cannot be uploaded
  (see the integration note).
- One policy version per company: a re-upload replaces it (no history yet).

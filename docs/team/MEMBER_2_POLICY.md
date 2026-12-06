# Member 2 — Policy

Read first: [CONTRIBUTING.md](CONTRIBUTING.md)

## You own
- `backend/policy/`
- `frontend/src/policy/`, `frontend/src/api/policy.js`

## Do not edit
- `main` directly
- Any file outside the list above (except UI edits — see CONTRIBUTING.md)
- `contracts/ajeer_contracts/` without approval from all members (see CONTRIBUTING.md §3)

## API (routes already wired in `app/main.py`)
| Endpoint | Request | Response | Called by |
|---|---|---|---|
| `POST /policies` | multipart: `company_id`, `file` | `UploadPolicyResponse` | Policy upload page |
| `GET /terms/{company_id}` | — | `PolicyTerms` | Gateway, decision inputs, policy page |
| `POST /search` | `SearchRequest` | `SearchResponse` | Gateway agent (`search_policy`) |

Models: `contracts/ajeer_contracts/policy.py`. `PolicyTerms` is the fixed extraction schema — Member 3's rules read it.

**Marketplace: many offices, each with its own policy.** Every endpoint and function uses `company_id`. Mock mode returns
one sample policy per office from `contracts/fixtures/policy/terms/<company_id>.json` (`CO-01`, `CO-02`, `CO-03`), so renters
can compare offices. `PolicyTerms` gained optional fee fields (`fuel_fee_per_eighth_sar`, `km_limit_per_day`, `extra_km_fee_sar`)
for the return report fees: extract them when the policy has them.

Najm and Taqdeer are out of scope. Tajeer (mocked) lives in the gateway (Member 4).

## Functions to implement
| File | Function | Returns |
|---|---|---|
| `app/core/ocr.py` | `extract_text(file_bytes, filename)` | full text |
| `app/core/extract.py` | `extract_terms(company_id, text)` | `PolicyTerms` |
| | `save_terms(terms)` / `load_terms(company_id)` | — / `PolicyTerms` |
| `app/core/rag.py` | `chunk_policy(text)` | `list[Clause]` |
| | `index_policy(company_id, text)` | `policy_id` |
| | `retrieve(company_id, question, top_k)` | `list[Clause]` |
| | `answer(company_id, question, top_k)` | `SearchResponse` with cited clauses |

## Research before building
- [ ] **Collect real policies**: rental agreements / terms from 3–5 Saudi rental offices (websites, apps, branch copies)
- [ ] **Unified compulsory motor insurance policy** (third-party) — official text and what it covers / excludes
- [ ] **Comprehensive insurance terms** from 2–3 insurers: deductible rules, exclusions, unlisted drivers
- [ ] Which terms are standard in every Saudi rental contract vs set by the company (from the collected policies)
- [ ] What renters actually ask about: extension, early return, late return, accident, who can drive → build the 50-question test set from this
- [ ] Every field in `PolicyTerms`: confirm it appears in real policies; propose additions to the team if something important is missing
- [ ] Choose OCR (Arabic quality), embedding model (Arabic + English), vector store — compare at least two each

## Tasks
- [ ] Pre-booking questions: before booking, the renter compares offices; Ask AJEER calls `/search` with each office's id. Your 50-question set must include pre-booking questions (deductible, insurance type, cancellation, documents needed)
- [ ] **Document archive per rental**: keep the documents of each rental (contract from Tajeer — mocked, pickup report, return report, receipt). Propose the endpoint in a contracts PR (e.g. `GET /rentals/{rental_id}/documents`) and agree with Member 4 who uploads each document
- [ ] OCR + extraction for all collected policies
- [ ] RAG with citations; refuse / low confidence when no clause supports the answer
- [ ] Fill `tests/eval_questions.jsonl` with 50 questions; report accuracy and citation accuracy
- [ ] Unit tests for your `app/core/` functions in `tests/test_core.py`; `tests/test_api.py` must keep passing
- [ ] React: policy upload page (`PolicyUpload.jsx`, route `/office/policy` in the office portal). Built in demo mode (simulated extraction): connect it to the policy API
- [ ] React: policy view with extracted terms (`PolicyView.jsx`); the car details page shows a short summary of the same terms
  Built in demo mode with the shared `Terms.jsx` (key numbers + clauses)

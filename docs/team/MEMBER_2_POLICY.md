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
| `POST /policies` | multipart: `office_id`, `file` | `UploadPolicyResponse` | Policy upload page |
| `GET /terms/{office_id}` | — | `PolicyTerms` | Gateway, decision inputs, policy page |
| `POST /search` | `SearchRequest` | `SearchResponse` | Gateway agent (`search_policy`) |

Models: `contracts/ajeer_contracts/policy.py`. `PolicyTerms` is the fixed extraction schema — Member 3's rules read it.

**One company, many branches.** The policy belongs to the company. Your API still names the key `office_id`; the gateway passes the `company_id` (e.g. `CO-01`) as that value. Rename `office_id` → `company_id` in a contracts PR (see Tasks).

**Not yours any more:** Tajeer. All external integrations (Najm, Taqdeer, Tajeer) live in the gateway (Member 4).

## Functions to implement
| File | Function | Returns |
|---|---|---|
| `app/core/ocr.py` | `extract_text(file_bytes, filename)` | full text |
| `app/core/extract.py` | `extract_terms(office_id, text)` | `PolicyTerms` |
| | `save_terms(terms)` / `load_terms(office_id)` | — / `PolicyTerms` |
| `app/core/rag.py` | `chunk_policy(text)` | `list[Clause]` |
| | `index_policy(office_id, text)` | `policy_id` |
| | `retrieve(office_id, question, top_k)` | `list[Clause]` |
| | `answer(office_id, question, top_k)` | `SearchResponse` with cited clauses |

## Research before building
- [ ] **Collect real policies**: rental agreements / terms from 3–5 Saudi rental offices (websites, apps, branch copies)
- [ ] **Unified compulsory motor insurance policy** (third-party) — official text and what it covers / excludes
- [ ] **Comprehensive insurance terms** from 2–3 insurers: deductible rules, exclusions, unlisted drivers
- [ ] Which terms are standard in every Saudi rental contract vs set by the company (from the collected policies)
- [ ] What renters actually ask about: extension, early return, late return, accident, who can drive → build the 50-question test set from this
- [ ] Every field in `PolicyTerms`: confirm it appears in real policies; propose additions to the team if something important is missing
- [ ] Choose OCR (Arabic quality), embedding model (Arabic + English), vector store — compare at least two each

## Tasks
- [ ] Contracts PR (all four approve): rename `office_id` → `company_id` in `contracts/ajeer_contracts/policy.py`, its fixtures, your service, `frontend/src/api/policy.js`, and tell Member 4 to drop the note in `backend/gateway/app/clients.py`
- [ ] Pre-booking questions: Ask AJEER calls `/search` with the company id and no rental. Your 50-question set must include pre-booking questions (deductible, cancellation, documents needed)
- [ ] **Document archive per rental**: keep the documents of each rental (contract from Tajeer — mocked, pickup report, return report, settlement). Propose the endpoint in a contracts PR (e.g. `GET /rentals/{rental_id}/documents`) and agree with Member 4 who uploads each document
- [ ] OCR + extraction for all collected policies
- [ ] RAG with citations; refuse / low confidence when no clause supports the answer
- [ ] Fill `tests/eval_questions.jsonl` with 50 questions; report accuracy and citation accuracy
- [ ] Unit tests for your `app/core/` functions in `tests/test_core.py`; `tests/test_api.py` must keep passing
- [ ] React: policy upload page (`PolicyUpload.jsx`)
- [ ] React: policy view with extracted terms (`PolicyView.jsx`)

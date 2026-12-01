# Member 2 — Policy

Read first: [CONTRIBUTING.md](CONTRIBUTING.md)

## You own
- `services/policy/`
- `frontend/src/policy/`

## Do not edit
- `main` directly
- Any folder outside the two above (except UI edits — see CONTRIBUTING.md)
- `contracts/` without approval from all members

## API
| Endpoint | Input | Output |
|---|---|---|
| `POST /policies` | Office policy file (PDF / image) | Policy id + extracted terms |
| `GET /terms/{office_id}` | Office id | Structured terms (deductible, coverage type, drivers, exclusions, fees) |
| `POST /search` | Question + office id | Answer + cited clause (ref + text) |

## Tasks
- [ ] `MOCK=true` mode returning `contracts/fixtures/policy/*.json`
- [ ] Collect 3–5 rental office policies, the unified compulsory motor policy, and comprehensive insurance terms
- [ ] OCR for Arabic and English policies
- [ ] Fixed extraction schema for policy terms
- [ ] RAG: chunking, embeddings, vector index, cited answers
- [ ] Test set: 50 questions with correct answers and expected clause
- [ ] Dockerfile for the service
- [ ] React: policy upload page
- [ ] React: policy viewer showing extracted terms

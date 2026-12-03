# Member 4 (Nouf) — Platform + Agent

Read first: [CONTRIBUTING.md](CONTRIBUTING.md)

## You own
- `backend/gateway/`
- `frontend/src/app/`, `frontend/src/chat/`, `frontend/src/ui/`, `frontend/src/mocks/`, `frontend/src/api/gateway.js`, `frontend/src/api/config.js`, frontend config files
- `docker-compose.yml`, `.github/`

## Do not edit
- `main` directly
- Any file outside the list above (except UI edits — see CONTRIBUTING.md)
- `contracts/ajeer_contracts/` without approval from all members (see CONTRIBUTING.md §3)

## API (routes already wired in `app/main.py`)
| Endpoint | Request | Response |
|---|---|---|
| `POST /auth/login` | `LoginRequest` | `LoginResponse` |
| `POST /rentals` · `GET /rentals/{id}` | `Rental` | `Rental` |
| `POST /rentals/{id}/photos` | multipart: `stage`, `view`, `taken_at`, `lat`, `lng`, `device_id`, `photo` | `PhotoRecord` |
| `POST /chat` | `ChatRequest` | `ChatResponse` |

Models: `contracts/ajeer_contracts/gateway.py`. Photos are saved under `/data/photos/<rental_id>/<stage>/<view>.jpg` (shared volume); stage `incident` is a photo the renter sends in chat.

## Functions to implement
| File | Function | Purpose |
|---|---|---|
| `app/clients.py` | `vision_inspect`, `vision_compare`, `policy_terms`, `policy_search`, `decision_decide`, `decision_estimate`, `decision_fees` | **Integration point** — one HTTP call per endpoint of the other services |
| `app/agent/tools.py` | `inspect_damage`, `search_policy`, `decide_liability`, `estimate_cost`, `calc_fees` | Agent tools; each wraps one client |
| `app/agent/agent.py` | `load_context(rental_id)`, `run(req)` | Tool-calling loop |
| `app/storage.py` | `lock_photo(...)`, `verify_photo(photo_id)`, `audit(...)` | Tamper-proof photos |
| `app/db.py` | `init_db`, `create_rental`, `get_rental` | PostgreSQL |
| `app/auth.py` | `login`, `require_role` | Auth and roles |

Agent rules: every answer cites a clause or sets `needs_staff=True`; low confidence → ask for another photo or escalate; amounts are estimates until staff confirms.

## Research before building
- [ ] **Tajeer (TGA)**: what an electronic contract contains, and whether inspection photos can be linked to it
- [ ] **PDPL**: rules for storing photos, GPS location and phone numbers; retention period; renter consent text
- [ ] **Tamper-proofing**: how to prove a photo was not edited (hash, write-once storage, timestamps) — what would hold up in a dispute
- [ ] **LLM for the agent**: compare 2–3 models on Arabic quality, tool calling, cost per conversation
- [ ] **Login**: phone + OTP options and cost

## Tasks
- [ ] Branch protection on `main`
- [ ] PostgreSQL schema: users, rentals, photos, damages (from vision), claims (from decision), audit_log
- [ ] Photo locking + audit log
- [ ] Clients for the three services (test against their mock mode first)
- [ ] Agent + test scenarios (damage photo, extension, early return, accident, unknown question)
- [ ] Unit tests for `storage.py`, `clients.py` and the agent in `tests/test_core.py`; `tests/test_api.py` must keep passing
- [ ] React: login and roles (`Login.jsx`), route guards
- [ ] React: "Ask AJEER" chat (`AskAjeer.jsx`)
- [ ] Nice to have: operations dashboard

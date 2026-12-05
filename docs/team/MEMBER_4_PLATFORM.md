# Member 4 (Nouf) — Platform + Agent

Read first: [CONTRIBUTING.md](CONTRIBUTING.md)

## You own
- `backend/gateway/` (including `app/integrations/`: Najm, Taqdeer, Tajeer — all mocked)
- `frontend/src/app/` (shell, routes, home, login, `reference/` design pages), `frontend/src/ui/` (shared theme and components), `frontend/src/chat/`, `frontend/src/mocks/`, `frontend/src/api/gateway.js`, `frontend/src/api/config.js`, frontend config files
- `docker-compose.yml`, `.github/`

## Do not edit
- `main` directly
- Any file outside the list above (except UI edits — see CONTRIBUTING.md)
- `contracts/ajeer_contracts/` without approval from all members (see CONTRIBUTING.md §3)

## API (routes already wired in `app/main.py`)
| Endpoint | Request | Response |
|---|---|---|
| `POST /auth/login` | `LoginRequest` | `LoginResponse` |
| `GET /cars?company_id&start_at&end_at&category` | query | `CarsResponse` |
| `POST /rentals` · `GET /rentals/{id}` | `Rental` | `Rental` (`contracted` after Tajeer) |
| `POST /rentals/{id}/pickup/acknowledge` | — | `Rental` (→ `active`) |
| `POST /rentals/{id}/photos` | multipart: `stage`, `view`, `taken_at`, `lat`, `lng`, `device_id`, `photo` | `PhotoRecord` |
| `POST /rentals/{id}/return?traffic_accident=` | — | `Claim` (rental → `returned`) |
| `POST /rentals/{id}/close` | — | `Rental` (Tajeer close → `closed`) |
| `GET /rentals/{id}/claim` | — | `Claim` |
| `POST /claims/{id}/damages/{damage_id}/review` | `ReviewDamageRequest` | `Claim` |
| `POST /claims/{id}/approve` · `/accept` · `/dispute` | — | `Claim` |
| `POST /chat` | `ChatRequest` (`company_id`, optional `rental_id`) | `ChatResponse` |

Models: `contracts/ajeer_contracts/gateway.py`. Photos are saved under `/data/photos/<rental_id>/<stage>/<view>.jpg` (shared volume); stage `incident` is a scratch photo the renter sends in Ask AJEER (informational only, never opens a claim).

## Functions to implement
| File | Function | Purpose |
|---|---|---|
| `app/clients.py` | `vision_inspect`, `vision_compare`, `policy_terms`, `policy_search`, `decision_decide`, `decision_estimate`, `decision_fees` | **Integration point** — one HTTP call per endpoint of the other services |
| `app/agent/tools.py` | `inspect_damage`, `search_policy`, `decide_liability`, `estimate_cost`, `calc_fees` | Agent tools; each wraps one client |
| `app/agent/agent.py` | `load_context(rental_id)`, `run(req)` | Tool-calling loop |
| `app/storage.py` | `lock_photo(...)`, `verify_photo(photo_id)` → `PhotoStatus`, `audit(...)` | Tamper-proof photos; tampered → audit log + excluded from charging |
| `app/db.py` | `init_db`, `available_cars`, `create_rental`, `get_rental`, `set_rental_status`, `close_rental` | PostgreSQL; availability computed from bookings |
| `app/claims.py` | `create_from_return`, `get_for_rental`, `review_damage`, `approve`, `accept`, `dispute` | Claim builder and status changes |
| `app/lifecycle.py` | done | Status rules (tested in `tests/test_core.py`) |
| `app/integrations/` | done (mocked) | `najm.get_report`, `taqdeer.get_assessment`, `tajeer.create_contract` / `close_contract` |
| `app/auth.py` | `login`, `require_role` | Auth and roles |

Agent rules: every answer cites a clause or sets `needs_staff=True`; low confidence → ask for another photo or escalate; amounts are estimates until staff confirms.

## Research before building
- [ ] **Tajeer (TGA)**: what an electronic contract contains, and whether inspection photos can be linked to it (the adapter stays mocked)
- [ ] **PDPL**: rules for storing photos, GPS location and phone numbers; retention period; renter consent text
- [ ] **Tamper-proofing**: how to prove a photo was not edited (hash, write-once storage, timestamps) — what would hold up in a dispute
- [ ] **LLM for the agent**: compare 2–3 models on Arabic quality, tool calling, cost per conversation
- [ ] **Login**: phone + OTP options and cost

## Tasks
- [ ] Branch protection on `main`
- [ ] PostgreSQL schema: users, cars, rentals (bookings), photos, claims, claim_damages, audit_log
- [ ] Photo locking + audit log
- [ ] Clients for the three services (test against their mock mode first)
- [ ] Agent + test scenarios (damage photo, extension, early return, accident, unknown question)
- [ ] Unit tests for `storage.py`, `clients.py` and the agent in `tests/test_core.py`; `tests/test_api.py` must keep passing
- [ ] React: login and roles (`Login.jsx`), route guards
- [x] React: "Ask AJEER" chat (`AskAjeer.jsx`): `/ask` (company policy) and `/chat/:rentalId` (contract + scratch photo)
- [ ] Claim builder (`claims.py`): compare → statuses → Najm → Taqdeer → decide → `awaiting_staff_review`
- [ ] Agree the `needs_confirmation` threshold with Member 1
- [ ] Remove the `office_id` note in `clients.py` after Member 2's rename
- [ ] Nice to have: operations dashboard

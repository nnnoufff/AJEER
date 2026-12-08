# Member 4 (Nouf) — Platform + Agent

Read first: [CONTRIBUTING.md](CONTRIBUTING.md)

## You own
- `backend/gateway/` (including `app/integrations/`: Tajeer and the payment provider — both mocked)
- `frontend/src/app/` (shell, routes, home, login, signup, `office/`, `renter/`), `frontend/src/demo/` (demo data and store), `frontend/src/ui/` (shared theme and components), `frontend/src/chat/`, `frontend/src/mocks/`, `frontend/src/api/gateway.js`, `frontend/src/api/config.js`, frontend config files
- `docker-compose.yml`, `.github/`

## Do not edit
- `main` directly
- Any file outside the list above (except UI edits — see CONTRIBUTING.md)
- `contracts/ajeer_contracts/` without approval from all members (see CONTRIBUTING.md §3)

## Your role
Everything that ties the system together: renter and office accounts, bookings and their statuses, payments and
Tajeer (mocked), the office dashboard (including the damage review screen that shows Sulaiman's results),
the return report builder, and "Ask AJEER" with search and booking by text or voice.

## API (routes already wired in `app/main.py`)
| Area | Endpoints |
|---|---|
| Accounts | `POST /auth/signup` (`SignupRequest`) · `POST /auth/login` (`LoginRequest` with `role`) → `LoginResponse` (`company_id` for office) |
| Offices and cars | `GET /companies` · `GET/POST /companies/{id}/cars` · `POST /cars/{id}/status` · `GET /cars/search` (→ decision `/search`) |
| Rentals | `POST /rentals` (`BookingRequest` → `requested`) · `GET /rentals/{id}` · `GET /me/rentals` · `GET /companies/{id}/rentals?status=` · `GET /companies/{id}/dashboard` · `POST /rentals/{id}/accept` (→ `contracted`, Tajeer) · `/reject` (→ `rejected`, refund) · `/pickup/acknowledge` (→ `active`) · `/photos` · `/return` (readings) · `/receive` (→ `returned`, builds the report) |
| Return report | `GET /rentals/{id}/report` · `POST /reports/{id}/damages/{d}/review` (`confirmed`, `repair_cost_sar`) · `/approve` · `/dispute` |
| Payments | `POST /payments` (`booking` or `return_report`) · `POST /payments/{id}/refund` |
| Chat | `POST /chat` (`company_id` and `rental_id` optional) → `ChatResponse` with `offers` and `booking_draft` |

Models: `contracts/ajeer_contracts/gateway.py` and `common.py`. Photos are saved under `/data/photos/<rental_id>/<stage>/<view>.jpg`;
stage `incident` is a scratch photo the renter sends in Ask AJEER (information only).

## Functions to implement
| File | Function | Purpose |
|---|---|---|
| `app/clients.py` | `vision_inspect`, `vision_compare`, `policy_terms`, `policy_search`, `decision_decide`, `decision_fees`, `decision_search` | **Integration point** — one HTTP call per endpoint of the other services |
| `app/auth.py` | `signup`, `login`, `require_role`, `require_office_of` | Two roles; an office acts only on its own company |
| `app/db.py` | companies, cars, `search_inputs`, rentals, `accept_rental`, `reject_rental`, `save_return_readings`, `dashboard` | PostgreSQL; availability computed from bookings |
| `app/reports.py` | `create_on_receive`, `get_for_rental`, `review_damage`, `approve`, `dispute`, `close_after_payment` | Return report builder |
| `app/payments.py` | `pay`, `refund` | Uses `integrations/payment.py` |
| `app/storage.py` | `lock_photo(...)`, `verify_photo(photo_id)` → `PhotoStatus`, `audit(...)` | Tamper-proof photos; tampered → audit log + excluded from charging |
| `app/agent/tools.py` | `search_cars`, `prepare_booking`, `inspect_damage`, `search_policy`, `decide_liability`, `calc_fees` | Agent tools; each wraps one client |
| `app/agent/agent.py` | `load_context(company_id, rental_id)`, `run(req)` | Tool-calling loop |
| `app/lifecycle.py` | done | Status rules (tested in `tests/test_core.py`) |
| `app/integrations/` | done (mocked) | `tajeer.create_contract` / `close_contract`, `payment.charge` / `refund` |

Agent rules: every policy answer cites a clause or sets `needs_staff=True`; the LLM never computes money; the agent never books
(it returns a `booking_draft` and the renter confirms); AJEER never estimates repair costs.

## Demo offices with a real published policy
Two offices use real published rental T&Cs (Member 2's corpus) under invented names, so the team can tell them apart.
The real company is never named in the UI without its written permission. Seeded from `backend/gateway/app/seed_offices.json`.

| company_id | name in AJEER | policy document (Member 2 key) |
|---|---|---|
| CO-04 | [مثال] مكتب هرمز | `hertz_tc` (eval id `EVAL-HERTZ`) |
| CO-05 | [مثال] مكتب الفهد | `theeb_tc` (eval id `EVAL-THEEB`) |

A term their policy does not give stays empty: AJEER answers "not in the office's contract" and never adds a clause or a number.
The policy service must index each document under this `company_id` and hide the real company name in clause text.

## Research before building
- [ ] **Tajeer (TGA)**: what an electronic contract contains; access needs a commercial registration and a TGA licence, so the adapter stays mocked (roadmap). Verify how the API is reached before saying it in the pitch
- [ ] **Payment provider**: hosted payment page options in KSA (test mode only); no card data in AJEER
- [ ] **PDPL**: rules for storing photos, GPS location and phone numbers; retention period; renter consent text
- [ ] **Tamper-proofing**: hash, write-once storage, timestamps — what would hold up in a dispute
- [ ] **LLM for the agent**: compare 2–3 models on Arabic quality, tool calling, cost per conversation
- [ ] **Voice**: Web Speech API Arabic quality (Chrome, Edge, Safari); privacy note (Chrome sends audio to Google)
- [ ] **Office visits**: how long an inspection takes today, disputes per month, losses from unproven damage (write down what they say)

## Tasks
- [ ] Branch protection on `main`
- [ ] Login and signup with two roles (`Login.jsx`, `Signup.jsx`), route guards (renter / office)
- [ ] Office dashboard (`app/office/Dashboard.jsx`): cars leaving and coming back today, "استلمت السيارة", requests, fleet counts, reports waiting
- [ ] Office fleet and bookings (`app/office/Fleet.jsx`, `Bookings.jsx`): add a car, status, accept / reject
- [ ] Damage review (`app/office/DamageReview.jsx`): pickup vs return photos with Sulaiman's damage marks, confirm / reject, repair cost, odometer and fuel check, approve, car → available or maintenance
- [ ] Renter: checkout and payment (`app/renter/Checkout.jsx`), my bookings (`app/renter/MyBookings.jsx`)
- [x] All screens in demo mode (`src/demo/`): renter, office portal, inspection, report, terms
- [x] Ask AJEER on every page (`chat/AgentDock.jsx`): offers and booking draft, voice (`chat/useVoice.js`), scratch photo — local demo brain (`chat/brain.js`)
- [ ] Connect the pages to the gateway (replace `useDemo()` with `src/api/`)
  - [x] Office pages (`VITE_DEMO=false`): dashboard, bookings (accept / reject / receive), fleet (add car, status), damage review
    on the real report (`office/officeApi.js`, `DamageReviewApi.jsx`). Checked in the browser on the real gateway and services.
    The gateway has no route to change a car's price or keep a car photo yet, so the fleet shows the price read-only.
  - [x] Renter pages (checkout, my bookings, pickup): checked in the browser on the real services
- [x] Ask AJEER chat (`AskAjeer.jsx`): `/ask` (marketplace) and `/chat/:rentalId` (contract + scratch photo)
- [x] PostgreSQL schema (`app/models.py`): companies, users, cars, rentals, photos, return_reports, report_damages, payments, audit_log
- [x] `app/db.py`: companies, cars, users, search inputs, bookings (overlap check, days x rate), accept (Tajeer mock), reject (refund), return readings, dashboard; errors 404/409 as JSON (`tests/test_db.py`, SQLite)
- [x] Login with phone + password (MVP, OTP later): PBKDF2 hash, JWT (`JWT_SECRET`), every real-mode route checks the role
  and that the rental or office is the user's own. Demo accounts: 0500000002 (renter), 0500000101 / 0500000104 / 0500000105
  (offices CO-01 / CO-04 / CO-05), password `ajeer123`. Photos at `/data/photos/...` are not behind the token yet (`<img>`).
- [ ] Set a real `JWT_SECRET` in `.env` before any shared deployment (the default is `change-me`)
- [x] Photo locking + audit log; return report builder (`reports.py`); payments (mocked provider); photos served at `/data/photos/...`
  (tests: `tests/test_reports.py`; checked end to end on real vision, policy and decision services)
- [x] Pickup odometer and fuel reading (`PickupRequest` with the acknowledgement): missing fuel and km over the daily limit
  are measured from them at return. The page warns below a quarter tank (TGA 4801, Art. 40)
- [x] Pickup page: photos and their damage check go through the gateway (`POST /rentals/{id}/photos/{stage}/{view}/inspect`
  inspects the stored, hash-checked photo); the browser never calls vision, policy or decision (terms: `GET /companies/{id}/terms`)
- [x] Clients for the three services (`app/clients.py`, errors keep the service's code)
- [x] Agent on the OpenAI API (`LLM_API_KEY`) with the policy tools: office policy, extracted terms, TGA violation tables; no key = quoted clause or hand-over (`tests/test_agent.py`)
- [x] Agent car search: `search_cars` (all offices, or the current office on its page) -> `offers`, `prepare_booking` -> `booking_draft`
  (never books). A car request with a day in it always starts with a search; the cheapest match gets a draft. The chat shows the cars,
  the draft and "شوف كل النتائج" (search page with dates and category). Search and the agent share `app/search.py`.
  A policy question (deductible, insurance, damage, late fee...) never gets the car tools, even with a car and a day in it;
  with no office selected it reads every office's terms (`office_terms`) and answers per office with that office's clause,
  plus the TGA regulation (`search_tga_rules`, scopes `TGA_RULE_SCOPES`, default `REG-TGA-PRIVATE,REG-TGA-APPS`).
  **Member 2:** those two regulations are not in the index yet, so the TGA part finds nothing until they are ingested.
- [x] Agent during a rental (`/chat` with `rental_id`, renter or office of that rental only): the booking (car, office,
  dates, total) is in the context and the rental's office policy is loaded. `calc_fees` (decision `/fees`) answers
  extension (cost, new end date, is the car free), late and early return. The late-fee answer is the tool's own steps.
- [ ] Agent tools still to build: scratch photo (`inspect_damage`), liability
- [x] Renter checkout on the gateway: `POST /rentals` + `POST /payments` (test payment). The renter accepts the price, insurance,
  deductible and cancellation policy first (TGA 4801, Art. 42, 47). Cancel before the office accepts → `cancelled`, refund
- [ ] Extension request the office accepts in the app (TGA Art. 34); today the agent gives the cost and the office confirms
- [ ] Unit tests in `tests/test_core.py`; `tests/test_api.py` must keep passing
- [ ] Agree the `needs_confirmation` threshold with Member 1
- [ ] Later: reminders before the end of the rental, extension requests

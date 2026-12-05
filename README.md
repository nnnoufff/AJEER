# AJEER

AI inspection and settlement platform for a car rental company and its branches.

The renter books a car, both sides photograph it at pickup and return, the system tells new damage from old,
and the settlement shows every amount with the clause it comes from. "Ask AJEER" answers questions before
and during the rental from the company policy and the rental contract.

> **Sample data.** Every number, clause and fixture in this repo is an example. Violation numbers and SAR fines
> mentioned in the pitch come from a news report of the regulation amendment, not the official text: present them
> as unverified. "TGA mandates digital technical-condition documentation" is an unverified assumption for the pitch.

---

## Contents
1. [Team](#team)
2. [System design](#system-design)
3. [Journey and who calls what](#journey-and-who-calls-what)
4. [Statuses](#statuses)
5. [Scope](#scope)
6. [Services and endpoints](#services-and-endpoints)
7. [Frontend](#frontend)
8. [Structure](#structure)
9. [Run locally](#run-locally)
10. [Rules](#rules)

---

## Team

| Member | Area | AI | Backend | Frontend | Guide |
|---|---|---|---|---|---|
| Member 1 (Sulaiman) | Vision | Damage segmentation, before/after comparison | `backend/vision` | `frontend/src/inspection` | [MEMBER_1_VISION.md](docs/team/MEMBER_1_VISION.md) |
| Member 2 (Raghad) | Policy | Policy OCR, clause extraction, RAG, document archive | `backend/policy` | `frontend/src/policy` | [MEMBER_2_POLICY.md](docs/team/MEMBER_2_POLICY.md) |
| Member 3 (Hassan) | Decision | Liability rules engine, repair-cost model, fees | `backend/decision` | `frontend/src/settlement` | [MEMBER_3_DECISION.md](docs/team/MEMBER_3_DECISION.md) |
| Member 4 (Nouf) | Platform + Agent | Orchestrator agent, external integrations (mocked) | `backend/gateway` | `frontend/src/app`, `frontend/src/ui`, `frontend/src/chat` | [MEMBER_4_PLATFORM.md](docs/team/MEMBER_4_PLATFORM.md) |

Rules for everyone: [CONTRIBUTING.md](docs/team/CONTRIBUTING.md)

---

## System design

### Architecture

The gateway is the only backend the renter-facing pages need for rentals, claims and chat. It calls the three
AI services and owns **every external integration** (Najm, Taqdeer, Tajeer). All three integrations are **mocked**:
fixed responses through the same interface a real integration would use.

```mermaid
flowchart LR
    subgraph Client["Frontend · React + Vite (MSW mocks)"]
        R["Renter pages<br/>home · cars · Ask AJEER · settlement"]
        S["Staff pages<br/>pickup · return · claim review · policy"]
    end

    subgraph GW["Gateway · Member 4 · :8000"]
        API["REST API<br/>rentals · photos · claims · chat"]
        AG["Ask AJEER agent<br/>LLM + tools"]
        LC["lifecycle.py<br/>status rules"]
        ST["storage.py<br/>sha256 · write-once · audit"]
        INT["integrations/<br/>najm · taqdeer · tajeer<br/>(mocked)"]
    end

    V["Vision · Member 1 · :8001<br/>/inspect · /compare"]
    P["Policy · Member 2 · :8002<br/>/policies · /terms · /search"]
    D["Decision · Member 3 · :8003<br/>/estimate · /decide · /fees"]
    DB[("PostgreSQL<br/>users · cars · rentals<br/>photos · claims · audit_log")]
    FS[("/data volume<br/>photos")]

    R --> API
    S --> API
    S -->|"upload policy"| P
    S -->|"live check per photo"| V
    API --> AG
    API --> LC
    API --> ST
    API --> INT
    AG --> V
    AG --> P
    AG --> D
    API --> V
    API --> D
    API --> P
    ST --> FS
    V --> FS
    API --> DB
```

### Rental lifecycle (end to end)

```mermaid
sequenceDiagram
    autonumber
    actor Renter
    actor Staff
    participant GW as Gateway
    participant TJ as Tajeer (mock)
    participant V as Vision
    participant NJ as Najm (mock)
    participant TQ as Taqdeer (mock)
    participant D as Decision

    Renter->>GW: GET /cars (dates)
    Renter->>GW: POST /rentals
    GW->>TJ: create_contract
    TJ-->>GW: contract no.
    Note over GW: rental = contracted
    Staff->>GW: 8 pickup photos (stage pickup)
    GW->>GW: sha256 + write-once + audit
    Staff->>V: /inspect per photo (pre-existing damage)
    Renter->>GW: POST /pickup/acknowledge
    Note over GW: rental = active
    Renter->>GW: Ask AJEER (scratch photo, informational only)
    Staff->>GW: 8 return photos (stage return)
    Staff->>GW: POST /rentals/{id}/return
    GW->>V: /compare (pickup vs return)
    Note over GW: damage statuses, photo hash check, rental = returned
    alt traffic accident
        GW->>NJ: get_report
        NJ-->>GW: renter fault %
    end
    GW->>TQ: get_assessment
    TQ-->>GW: amount
    GW->>D: /estimate + /decide (chargeable damages only)
    Note over GW: claim = awaiting_staff_review
    Staff->>GW: review needs_confirmation, then approve
    Note over GW: claim = staff_approved
    Renter->>GW: accept (or dispute)
    Note over GW: claim = closed (or disputed)
    Staff->>GW: POST /rentals/{id}/close
    GW->>TJ: close_contract
    Note over GW: rental = closed
```

### Ask AJEER

```mermaid
flowchart TD
    Q["Question (+ optional scratch photo)"] --> C{"rental_id?"}
    C -- "no · before booking" --> CP["Context: company policy<br/>(company_id)"]
    C -- "yes · during rental" --> CR["Context: rental + contract + company policy"]
    CP --> L["LLM picks tools"]
    CR --> L
    L --> T1["search_policy → Policy /search"]
    L --> T2["inspect_damage → Vision /inspect"]
    L --> T3["estimate_cost / decide_liability → Decision"]
    L --> T4["calc_fees → Decision /fees"]
    T1 & T2 & T3 & T4 --> A["Answer + cited clause<br/>is_estimate = true"]
    A --> N{"clause found and confident?"}
    N -- no --> H["needs_staff = true<br/>hand off to branch staff"]
    N -- yes --> OK["Reply"]
```

Agent rules (`backend/gateway/app/agent/agent.py`):
- every answer cites a clause, or sets `needs_staff=true`
- the LLM never computes money or decides liability: tools do
- amounts are estimates until staff approve the claim
- a scratch photo during the rental gets a preliminary range and the clause, **for information only**: it never opens a claim and never changes a status

---

## Journey and who calls what

| # | Step | Page (owner) | Calls | Status after |
|---|---|---|---|---|
| 0 | Search cars | `app/reference/Cars` (M4 design) | gateway `GET /cars` (availability from bookings) | — |
| 1 | Book | — (M4) | gateway `POST /rentals` → Tajeer adapter `create_contract` | rental `contracted` |
| 2 | Pickup | `inspection/PickupCapture` (M1) | gateway `POST /rentals/{id}/photos` (stage `pickup`) · vision `POST /inspect` · gateway `POST /rentals/{id}/pickup/acknowledge` | rental `active` |
| 3 | During the rental | `chat/AskAjeer` (M4) | gateway `POST /chat` (+ `POST /photos` stage `incident`) | no change |
| 4 | Return | `inspection/ReturnCompare` (M1) | gateway `POST /rentals/{id}/photos` (stage `return`) · gateway `POST /rentals/{id}/return` → vision `/compare` | rental `returned`, claim created |
| 5 | Claim | — (gateway) | Najm adapter (if accident) → Taqdeer adapter → decision `/estimate`, `/decide` | claim `awaiting_staff_review` |
| 6 | Staff review | `inspection/ReturnCompare` (M1) + `settlement/Settlement` (M3) | gateway `POST /claims/{id}/damages/{d}/review`, `POST /claims/{id}/approve` | claim `staff_approved` |
| 7 | Settlement | `settlement/Settlement` (M3) | gateway `GET /rentals/{id}/claim`, `POST /claims/{id}/accept` or `/dispute` | claim `closed` / `disputed` |
| 8 | Close | — (M4) | gateway `POST /rentals/{id}/close` → Tajeer adapter `close_contract` | rental `closed` |
| — | Before booking | `chat/AskAjeer` at `/ask` (M4) | gateway `POST /chat` with `company_id` only | — |
| — | Setup | `policy/PolicyUpload` (M2) | policy `POST /policies` | — |

Photos are stored by the gateway under the shared `/data` volume (`/data/photos/<rental_id>/<stage>/<view>.jpg`); other services read them from there.

---

## Statuses

All enums live in `contracts/ajeer_contracts/gateway.py`. Allowed moves are enforced in `backend/gateway/app/lifecycle.py` (tested in `backend/gateway/tests/test_core.py`).

### Rental
```mermaid
stateDiagram-v2
    [*] --> contracted: booked, Tajeer contract no. confirmed
    contracted --> active: renter acknowledged the pickup report
    active --> returned: return inspection done
    returned --> closed: contract closed in Tajeer (mocked)
    closed --> [*]
```

### Claim
```mermaid
stateDiagram-v2
    [*] --> awaiting_najm: traffic accident
    [*] --> awaiting_taqdeer: no accident (Najm skipped)
    awaiting_najm --> awaiting_taqdeer: Najm fault %
    awaiting_najm --> awaiting_staff_review
    awaiting_taqdeer --> awaiting_staff_review: Taqdeer amount
    awaiting_staff_review --> staff_approved: staff confirmed the amounts
    staff_approved --> closed: renter accepts
    staff_approved --> disputed: renter disputes
    disputed --> closed
    closed --> [*]
```

### Damage, photo, car

| Model | Values | Charged? |
|---|---|---|
| Damage | `new` (found at return, confidence ≥ threshold) | yes |
| | `pre_existing` (already at pickup) | never |
| | `needs_confirmation` (low confidence) → staff `confirmed` or `rejected` | only after `confirmed` |
| Photo | `verified` (hash matches) | yes |
| | `tampered` (hash mismatch: logged in `audit_log`) | never |
| Car | `available`, `rented`, `maintenance` | — |

Car availability **for given dates** is not a status: it is computed from bookings (rentals that overlap the dates).

**Fault (from Najm):** renter 0% → `other_party` · 100% → `renter` · anything else or no report → `unknown` (staff review).
When the renter is 0% at fault, **the renter pays nothing**: the Taqdeer amount goes to the other party's insurer.

---

## Scope

| In scope | Out of scope |
|---|---|
| Booking from company branches, availability by dates | Payments |
| 8-photo pickup and return inspection, tamper-proof photos | A formal in-rental incident report |
| New vs pre-existing damage, staff confirmation for low confidence | Real Najm / Taqdeer / Tajeer APIs (all mocked) |
| Settlement with cited clauses, accept / dispute | Handling a dispute inside the app (staff take it offline) |
| Ask AJEER before and during the rental (scratch photo = information only) | |

---

## Services and endpoints

Every service runs with `MOCK=true` and returns its fixture from `contracts/fixtures/<area>/`.

| Service | Port | Endpoints | Contract |
|---|---|---|---|
| Gateway (M4) | 8000 | `POST /auth/login` · `GET /cars` · `POST /rentals` · `GET /rentals/{id}` · `POST /rentals/{id}/pickup/acknowledge` · `POST /rentals/{id}/photos` · `POST /rentals/{id}/return` · `POST /rentals/{id}/close` · `GET /rentals/{id}/claim` · `POST /claims/{id}/damages/{damage_id}/review` · `POST /claims/{id}/approve` · `/accept` · `/dispute` · `POST /chat` | `gateway.py` |
| Vision (M1) | 8001 | `POST /inspect` · `POST /compare` | `vision.py` |
| Policy (M2) | 8002 | `POST /policies` · `GET /terms/{office_id}` · `POST /search` | `policy.py` |
| Decision (M3) | 8003 | `POST /decide` · `POST /estimate` · `POST /fees` | `decision.py` |

`office_id` in the policy service is the **company** id (e.g. `CO-01`). Member 2 renames it to `company_id` in a contracts PR.

Each service has `/docs` (Swagger) and `/health`.

---

## Frontend

React 18 + Vite, Arabic, full RTL, IBM Plex Sans Arabic, sand accent. WCAG AA contrast, 44px touch targets, `prefers-reduced-motion` respected.

| Route | Page | Owner |
|---|---|---|
| `/` | Home: 3D car, search, journey | M4 |
| `/ask` | Ask AJEER before booking (company policy) | M4 |
| `/chat/:rentalId` | Ask AJEER during a rental (contract + scratch photo) | M4 |
| `/reference/cars` · `/reference/inspection` · `/reference/settlement` | **Design references** for the owners' real pages | M4 (for M1, M3) |
| `/login` | Phone + OTP | M4 |
| `/pickup/:rentalId` · `/return/:rentalId` | Inspection pages | M1 |
| `/settlement/:rentalId` | Settlement page | M3 |
| `/policy/upload` · `/policy/:companyId` | Policy pages | M2 |

Shared UI in `frontend/src/ui/` (import from `src/ui/index.js`): theme tokens (`theme.css`), components (`ui.css`), `Nav`, `Footer`, `PageHead`, `Icon`, `useReveal`, `useInView`, `useCountUp`, `CarOutline`. The 3D car (`ui/CarModel.jsx`) is lazy-loaded.

**3D car model:** `frontend/public/models/lx700h.glb` is a third-party asset (the Lexus model and brand belong to Toyota), used for the demo only. It is git-ignored: get it from the team drive. Do not use TGA, Najm or Tajeer logos or colors.

---

## Structure

```
AJEER/
├── contracts/                      # Shared contracts — rules in CONTRIBUTING.md §3
│   ├── ajeer_contracts/            # Pydantic models: common, vision, policy, decision, gateway
│   ├── fixtures/                   # Sample responses used in mock mode (backend + frontend)
│   └── tests/                      # Every fixture must match its model
├── backend/
│   ├── vision/                     # Member 1 — app/core/: detect.py, compare.py
│   ├── policy/                     # Member 2 — app/core/: ocr.py, extract.py, rag.py
│   ├── decision/                   # Member 3 — app/core/: rules.py, cost.py, fees.py
│   └── gateway/                    # Member 4
│       └── app/
│           ├── main.py             # routes
│           ├── clients.py          # calls to vision, policy, decision
│           ├── integrations/       # najm.py, taqdeer.py, tajeer.py (mocked)
│           ├── lifecycle.py        # status rules (rental, claim, damage)
│           ├── claims.py           # claim builder
│           ├── agent/              # Ask AJEER: agent.py, tools.py
│           ├── storage.py          # tamper-proof photos + audit log
│           ├── db.py · auth.py
│   # each service: app/main.py (routes), app/config.py, tests/, Dockerfile, requirements.txt
├── frontend/                       # React + Vite
│   └── src/
│       ├── api/                    # One file per service: the functions pages call
│       ├── mocks/                  # MSW handlers (Member 4)
│       ├── ui/                     # Member 4 — shared theme and components
│       ├── app/                    # Member 4 — shell, routes, home, login, reference/ designs
│       ├── chat/                   # Member 4 — Ask AJEER
│       ├── inspection/             # Member 1 — pickup capture, return comparison
│       ├── policy/                 # Member 2 — policy upload, policy view
│       └── settlement/             # Member 3 — settlement
├── docs/team/                      # Member guides + CONTRIBUTING.md
├── data/                           # Not committed
├── CLAUDE.md                       # Project rules for AI assistants
├── docker-compose.yml              # Member 4
├── .env.example
└── .github/workflows/ci.yml        # Member 4
```

---

## Run locally

```bash
# Everything (mock mode)
cp .env.example .env
docker compose up --build
# frontend http://localhost:5173 · gateway :8000 · vision :8001 · policy :8002 · decision :8003

# One service without Docker (Python 3.11+)
pip install -e contracts -r backend/<service>/requirements.txt
cd backend/<service> && MOCK=true uvicorn app.main:app --reload
MOCK=true pytest -q

# Contracts
cd contracts && pytest -q

# Frontend only (MSW mocks, no backend needed)
cd frontend && npm install && npm run dev
```

CI (`.github/workflows/ci.yml`) runs the contracts tests, every service's tests in mock mode, and the frontend build on every PR.

---

## Rules

- `main` changes only through a PR with one approval; CI must pass.
- Work only in your own folders. UI-only edits to another member's page: separate PR, tag the owner.
- `contracts/ajeer_contracts/` changes need all four members. Update the fixture in the same PR.
- Never commit data, weights, photos, the 3D model, `.env` or keys.

Full rules: [CONTRIBUTING.md](docs/team/CONTRIBUTING.md)

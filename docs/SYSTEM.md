# AJEER — system guide

For developers: how the system is built, its statuses, services, and how to run and deploy it.
Team guides: [Sulaiman](team/MEMBER_1_VISION.md) · [Raghad](team/MEMBER_2_POLICY.md) · [Hassan](team/MEMBER_3_DECISION.md) · [Nouf](team/MEMBER_4_PLATFORM.md) · Tasks: [TASKS.md](team/TASKS.md) · Rules: [CONTRIBUTING.md](team/CONTRIBUTING.md)

## Contents
1. [Architecture](#architecture)
2. [A rental, start to finish](#a-rental-start-to-finish)
3. [Statuses](#statuses)
4. [Ask AJEER](#ask-ajeer)
5. [Services and endpoints](#services-and-endpoints)
6. [Frontend](#frontend)
7. [Run locally](#run-locally)
8. [Deploy](#deploy)
9. [Structure](#structure)
10. [Data, facts and credits](#data-facts-and-credits)

---

## Architecture

Two portals, **renter** and **office**, share one frontend. The gateway is the only backend the pages call. It
calls the three AI services and owns the external integrations (Tajeer and the payment provider), both **mocked**.

```mermaid
flowchart LR
    classDef ink fill:#2a1712,stroke:#2a1712,color:#ffffff
    classDef gold fill:#f6e7d6,stroke:#c8894a,color:#2a1712
    classDef cream fill:#fbf8f5,stroke:#ebe2d9,color:#2a1712

    R["Renter portal<br/>search · book · pay · pickup · return · report"]:::cream
    O["Office portal<br/>dashboard · bookings · fleet · review · maintenance"]:::cream
    GW["Gateway · Nouf<br/>accounts · rentals · photos · reports · payments<br/>Ask AJEER agent · lifecycle · integrations"]:::ink
    V["Vision · Sulaiman<br/>/inspect · /compare"]:::gold
    P["Policy · Raghad<br/>/policies · /terms · /search"]:::gold
    D["Decision · Hassan<br/>/decide · /fees · /search"]:::gold
    DB[("PostgreSQL<br/>offices · users · cars · rentals<br/>photos · reports · payments · audit")]:::cream
    INT["Tajeer · payment<br/>(mocked)"]:::cream

    R --> GW
    O --> GW
    GW --> V
    GW --> P
    GW --> D
    GW --> DB
    GW --> INT
```

---

## A rental, start to finish

```mermaid
sequenceDiagram
    autonumber
    actor Renter
    actor Office
    participant GW as Gateway
    participant D as Decision
    participant V as Vision

    Renter->>GW: search (form or Ask AJEER: budget + dates)
    GW->>D: /search across offices
    D-->>GW: offers, cheapest first
    Renter->>GW: book and pay
    Note over GW: rental = requested
    Office->>GW: accept (Tajeer contract) or reject (refund)
    Note over GW: rental = contracted
    Renter->>GW: 8 pickup photos, odometer and fuel
    GW->>V: /inspect (damage already there)
    Renter->>GW: acknowledge the pickup report
    Note over GW: rental = active
    Renter->>GW: 8 return photos, odometer and fuel (early return allowed)
    Office->>GW: "استلمت السيارة"
    GW->>V: /compare pickup vs return
    GW->>D: /fees (late, early, fuel, km)
    Note over GW: rental = returned · report = awaiting_office_review
    Office->>GW: confirm or reject each damage + repair cost
    GW->>D: /decide (who pays, capped by the contract)
    Office->>GW: approve
    Renter->>GW: pay (or dispute)
    Note over GW: report and rental = closed · car available
```

A full run of this flow against the real services: `backend/gateway/scripts/scenario_check.py`.

---

## Statuses

Enums live in `contracts/ajeer_contracts/` (`gateway.py`, `common.py`); allowed moves in
`backend/gateway/app/lifecycle.py`.

```mermaid
stateDiagram-v2
    [*] --> requested: booked and paid
    requested --> contracted: office accepted (Tajeer)
    requested --> rejected: office rejected · refund
    requested --> cancelled: renter cancelled · refund
    contracted --> cancelled: office cancelled before pickup · refund
    contracted --> active: renter acknowledged pickup
    active --> returned: office received the car
    returned --> closed: report closed
```

| | Values | Charged? |
|---|---|---|
| **Return report** | `awaiting_office_review` → `awaiting_renter` → `closed` (paid) or `disputed`; a total of 0 closes at approval | — |
| **Damage** | `new`, `needs_confirmation` → office `confirmed` or `rejected` | only `confirmed`, with a repair cost |
| | `pre_existing` (seen at pickup) | never |
| **Photo** | `verified` · `tampered` (hash mismatch, logged) | tampered: never |
| **Car** | `available`, `rented`, `awaiting_review`, `maintenance` — availability for dates is computed from bookings | — |
| **Payment** | `pending`, `paid`, `failed`, `refunded` | — |

**Who pays a confirmed damage:** pre-existing or normal wear → office · contract breach → renter, full cost ·
comprehensive → `min(repair cost, deductible)` · third party → renter, full cost.

---

## Ask AJEER

A floating button on every page that knows where it is. Text, or voice turned into text in the browser.

- **No rental:** marketplace search by budget and dates; returns offers and a booking draft (the renter confirms).
- **During a rental:** answers from that office's policy; a scratch photo gets the contract cap and the clause, for information only.
- **Office staff:** questions about their own office's bookings, income and fleet — never another office's.
- Every policy answer cites a clause or hands over to staff. Numbers come only from tools, never from the model.

Runs on the OpenAI API (`LLM_API_KEY`). Without a key it quotes the clause or hands over to staff.

---

## Services and endpoints

Every service also runs with `MOCK=true` and returns its fixture from `contracts/fixtures/<area>/`. Each has `/docs` and `/health`.

| Service | Owner | Endpoints |
|---|---|---|
| **Gateway** | Nouf | **Accounts** `POST /auth/signup` · `/auth/login`<br/>**Offices and cars** `GET /companies` · `GET/POST /companies/{id}/cars` · terms, policy, income, dashboard, maintenance · `GET /cars/search` · `POST /cars/{id}/status` · `/photos` · `/service`<br/>**Rentals** `POST /rentals` · `GET /rentals/{id}` · `GET /me/rentals` · `GET /companies/{id}/rentals` · `/accept` · `/reject` · `/cancel` · `/office-cancel` · `/extensions` · `/pickup/acknowledge` · `/photos` · `/return` · `/receive`<br/>**Reports** `GET /rentals/{id}/report` · `POST /reports/{id}/damages/{d}/review` · `/approve` · `/dispute` · `/resolve`<br/>**Renters** reputation and deposit suggestion<br/>**Payments** `POST /payments` · `/payments/{id}/refund` · **Chat** `POST /chat` |
| **Vision** | Sulaiman | `POST /inspect` · `POST /compare` |
| **Policy** | Raghad | `POST /policies` · `GET /terms/{company_id}` · `POST /search` |
| **Decision** | Hassan | `POST /decide` · `POST /fees` · `POST /search` |

---

## Frontend

React 18 + Vite, Arabic, full RTL, IBM Plex Sans Arabic. Warm off-white, white cards, deep brown and gold. The
logo is the word أجير drawn as a car (`ui/AjeerLogo.jsx`). WCAG AA contrast, 44px touch targets,
`prefers-reduced-motion` respected. Shared UI in `frontend/src/ui/` (import from `src/ui/index.js`).

| Route | Page | Owner |
|---|---|---|
| `/` | Home: 3D car, search, how it works | Nouf |
| `/login` · `/signup` | Renter or office account | Nouf |
| `/search` · `/cars/:carId` | Search and compare offices · car details | Hassan |
| `/checkout/:carId` · `/my/bookings` | Booking and payment · my bookings | Nouf |
| `/pickup/:rentalId` · `/return/:rentalId` | Guided photo capture | Sulaiman |
| `/report/:rentalId` | Return report: pay or dispute | Hassan |
| `/office` · `/office/bookings` · `/office/fleet` · `/office/review/:rentalId` | Office portal | Nouf |
| `/office/maintenance` | Predictive maintenance | Jana |
| `/office/policy` · `/policy/:companyId` | Office terms and policy upload · public terms | Raghad |

Modes: `VITE_MOCK=true` runs every page on MSW mocks with no backend; `VITE_DEMO=true` runs on demo data in the
browser; `VITE_DEMO=false` uses the real gateway (`VITE_GATEWAY_URL`).

---

## Run locally

```bash
# Contracts
cd contracts && pytest -q

# One service (Python 3.11+)
pip install -e contracts -r backend/<service>/requirements.txt
cd backend/<service> && MOCK=true pytest -q
cd backend/<service> && MOCK=true uvicorn app.main:app --reload

# Frontend
cd frontend && npm install && npm run dev        # http://localhost:5173
cd frontend && npm run build

# Everything in Docker (mock mode): gateway :8000 · vision :8001 · policy :8002 · decision :8003
cp .env.example .env && docker compose up --build
```

On Windows without Docker, `deploy/local/start-local.ps1` starts the real services (gateway :8000, vision :8101,
policy :8102, decision :8103) on a local SQLite database; `-Stop` stops them.

CI runs the contracts tests, every service's tests and the frontend build on every PR.

---

## Deploy

```
Vercel (frontend) ──HTTPS──> Hugging Face Space: gateway :7860 ──> vision · policy · decision (127.0.0.1)
                                      ├── Neon Postgres: accounts, bookings, reports, photo copies
                                      └── private HF repo: damage model + policy index, fetched at start
```

Step by step: [deploy/hf/DEPLOY.md](../deploy/hf/DEPLOY.md) (Mac: [DEPLOY_MAC.md](../deploy/hf/DEPLOY_MAC.md)).
Secrets live only in the Space settings, never in git.

---

## Structure

```
AJEER/
├── contracts/            shared Pydantic models + fixtures (changes need all four members)
├── backend/
│   ├── vision/           Sulaiman — detect.py, compare.py
│   ├── policy/           Raghad   — ocr.py, extract.py, rag.py
│   ├── decision/         Hassan   — rules.py, fees.py, search.py
│   └── gateway/          Nouf     — routes, db, storage, reports, payments, agent/, integrations/
├── frontend/src/
│   ├── app/              Nouf     — shell, home, login, renter/, office/
│   ├── ui/ · chat/       Nouf     — shared UI, Ask AJEER
│   ├── search/ · settlement/   Hassan
│   ├── inspection/       Sulaiman
│   └── policy/           Raghad
├── deploy/               hf/ (Space) · local/ (Windows)
├── docs/team/            guides, tasks, rules
└── data/                 not committed
```

---

## Data, facts and credits

- **Offices.** The live catalogue (`backend/gateway/app/catalog.json`) lists real rental offices, shown with their
  permission. Offices `CO-01`..`CO-03` in the fixtures are examples. Payment and Tajeer are test integrations: no real
  money and no real contract.
- **Unverified facts.** Violation numbers and SAR fines come from a news report of the regulation amendment, not
  the official text. "TGA mandates digital technical-condition documentation" is an assumption for the pitch.
- **No deposit** is held in the MVP; the deposit shown to offices is a suggestion only.
- **Never committed:** data, model weights, photos, `.env` or keys.
- **3D car.** The model in `frontend/public/models/lx700h.glb` is by
  [parsaBABALOO](https://github.com/parsaBABALOO/Lexus-LX700h-Cinematic-3D-Experience), used with his permission
  and credited on the site. Lexus and Toyota are trademarks of their owner; AJEER is not linked to them.


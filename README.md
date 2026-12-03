# AJEER

AI inspection and settlement platform for car rental offices.

## Team

| Member | Area | AI | Backend | Frontend | Guide |
|---|---|---|---|---|---|
| Member 1 | Vision | Damage segmentation, before/after comparison | `backend/vision` | `frontend/src/inspection` | [MEMBER_1_VISION.md](docs/team/MEMBER_1_VISION.md) |
| Member 2 | Policy | Policy OCR, clause extraction, RAG | `backend/policy` | `frontend/src/policy` | [MEMBER_2_POLICY.md](docs/team/MEMBER_2_POLICY.md) |
| Member 3 | Decision | Liability rules engine, repair-cost model, fees | `backend/decision` | `frontend/src/settlement` | [MEMBER_3_DECISION.md](docs/team/MEMBER_3_DECISION.md) |
| Member 4 (Nouf) | Platform + Agent | Orchestrator agent | `backend/gateway` | `frontend/src/app`, `frontend/src/chat` | [MEMBER_4_PLATFORM.md](docs/team/MEMBER_4_PLATFORM.md) |

Rules for everyone: [CONTRIBUTING.md](docs/team/CONTRIBUTING.md)

## Flow

| Step | Page (owner) | Calls |
|---|---|---|
| 1. Pickup | `inspection/PickupCapture` (M1) | gateway `POST /rentals/{id}/photos` (stage `pickup`) → vision `POST /inspect` |
| 2. Return | `inspection/ReturnCompare` (M1) | gateway `POST /rentals/{id}/photos` (stage `return`) → vision `POST /compare` |
| 3. Settlement | `settlement/Settlement` (M3) | policy `GET /terms/{office_id}` → decision `POST /estimate` → `POST /decide` → `POST /fees` |
| 4. Ask AJEER | `chat/AskAjeer` (M4) | gateway `POST /chat` → agent calls vision, policy, decision |
| Setup | `policy/PolicyUpload` (M2) | policy `POST /policies` |

Photos are stored by the gateway under the shared `/data` volume; other services read them from there.

## Structure

```
AJEER/
├── contracts/                      # Shared contracts — rules in CONTRIBUTING.md §3
│   ├── ajeer_contracts/            # Pydantic models: common, vision, policy, decision, gateway
│   ├── fixtures/                   # Sample responses used in mock mode (backend + frontend)
│   └── tests/                      # Every fixture must match its model
├── backend/
│   ├── vision/                     # Member 1
│   │   └── app/core/               # detect.py, compare.py
│   ├── policy/                     # Member 2
│   │   └── app/core/               # ocr.py, extract.py, rag.py
│   ├── decision/                   # Member 3
│   │   └── app/core/               # rules.py, cost.py, fees.py
│   └── gateway/                    # Member 4
│       └── app/                    # clients.py, agent/, storage.py, db.py, auth.py
│   # each service: app/main.py (routes), app/config.py, tests/, Dockerfile, requirements.txt
├── frontend/                       # React + Vite
│   └── src/
│       ├── api/                    # One file per service: the functions pages call
│       ├── ui/                     # Member 4 — design tokens + shared components (use these)
│       ├── mocks/                  # MSW handlers (Member 4)
│       ├── app/                    # Member 4 — shell, routes, login
│       ├── chat/                   # Member 4 — Ask AJEER
│       ├── inspection/             # Member 1 — pickup capture, return comparison
│       ├── policy/                 # Member 2 — policy upload, policy view
│       └── settlement/             # Member 3 — settlement
├── docs/team/                      # Member guides + CONTRIBUTING.md
├── data/                           # Not committed
├── docker-compose.yml              # Member 4
├── .env.example
└── .github/workflows/ci.yml        # Member 4
```

# AJEER

AI inspection and settlement platform for car rental offices.

## Team

| Member | Area | AI | Backend | Frontend | Guide |
|---|---|---|---|---|---|
| Member 1 | Vision | Damage segmentation, before/after comparison | `services/vision` | `frontend/src/inspection` | [MEMBER_1_VISION.md](docs/team/MEMBER_1_VISION.md) |
| Member 2 | Policy | Policy OCR, clause extraction, RAG | `services/policy` | `frontend/src/policy` | [MEMBER_2_POLICY.md](docs/team/MEMBER_2_POLICY.md) |
| Member 3 | Decision | Liability rules engine, repair-cost model, fees | `services/decision` | `frontend/src/settlement` | [MEMBER_3_DECISION.md](docs/team/MEMBER_3_DECISION.md) |
| Member 4 (Nouf) | Platform + Agent | Orchestrator agent | `services/gateway` | `frontend/src/app`, `frontend/src/chat` | [MEMBER_4_PLATFORM.md](docs/team/MEMBER_4_PLATFORM.md) |

Rules for everyone: [CONTRIBUTING.md](docs/team/CONTRIBUTING.md)

## Structure

```
AJEER/
├── contracts/                      # Shared contracts — change only with all 4 approvals
│   ├── ajeer_contracts/            # Pydantic models: common, vision, policy, decision, gateway
│   ├── fixtures/                   # Sample responses used in mock mode (backend + frontend)
│   └── tests/                      # Every fixture must match its model
├── services/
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

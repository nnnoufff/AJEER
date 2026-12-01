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
├── contracts/                 # Shared API contracts (all members, by agreement)
│   ├── openapi/               # vision.yaml, policy.yaml, decision.yaml, gateway.yaml
│   └── fixtures/              # Sample JSON responses used by mocks
├── services/
│   ├── vision/                # Member 1 — FastAPI + damage model
│   ├── policy/                # Member 2 — FastAPI + RAG
│   ├── decision/              # Member 3 — FastAPI + rules + cost model
│   └── gateway/               # Member 4 — FastAPI + agent + database
├── frontend/                  # React
│   └── src/
│       ├── app/               # Member 4 — shell, routing, auth, roles
│       ├── chat/              # Member 4 — "Ask AJEER" chat
│       ├── inspection/        # Member 1 — pickup capture, return comparison
│       ├── policy/            # Member 2 — policy upload and viewer
│       ├── settlement/        # Member 3 — settlement and dispute
│       └── mocks/             # MSW handlers built from contracts/fixtures
├── data/                      # Not committed (see .gitignore)
├── docs/
│   └── team/                  # One guide per member + CONTRIBUTING.md
├── docker-compose.yml         # Member 4
└── .github/workflows/         # Member 4 — CI
```

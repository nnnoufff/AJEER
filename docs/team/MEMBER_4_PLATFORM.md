# Member 4 (Nouf) — Platform + Agent

Read first: [CONTRIBUTING.md](CONTRIBUTING.md)

## You own
- `services/gateway/`
- `frontend/src/app/`, `frontend/src/chat/`, `frontend/src/mocks/`
- `docker-compose.yml`, `.github/`

## Do not edit
- `main` directly
- Any folder outside the ones above (except UI edits — see CONTRIBUTING.md)
- `contracts/` without approval from all members

## API
| Endpoint | Input | Output |
|---|---|---|
| `POST /auth/login` | Credentials | Token + role (staff / renter) |
| `POST /rentals` / `GET /rentals/{id}` | Rental data | Rental record |
| `POST /rentals/{id}/photos` | In-app photo + time + GPS + device id | Locked photo record (hash) |
| `POST /chat` | Message (+ optional photo) + rental id | Agent answer + cited clause |

## Agent
One LLM with tool calling, rental context preloaded. Tools call the other services:
- `inspect_damage` → vision `/inspect`
- `search_policy` → policy `/search`
- `decide_liability` → decision `/decide`
- `estimate_cost` → decision `/estimate`
- `calc_fees` → decision `/fees`

Rules: every answer cites a clause or escalates to staff; low confidence → ask for another photo; amounts are estimates until staff confirms.

## Tasks
- [ ] Repo setup, `.gitignore`, branch protection on `main`
- [ ] `contracts/` skeleton and fixtures (with the team)
- [ ] `docker-compose.yml` running all services with `MOCK=true`
- [ ] GitHub Actions: lint, tests, contract checks
- [ ] Gateway FastAPI + PostgreSQL (rentals, photos, claims)
- [ ] Tamper-proof photo storage: hash, timestamp, GPS, audit log
- [ ] Agent with the five tools + test scenarios
- [ ] React shell: routing, login, roles
- [ ] React: MSW mock handlers from `contracts/fixtures/`
- [ ] React: "Ask AJEER" chat page
- [ ] Nice to have: operations dashboard

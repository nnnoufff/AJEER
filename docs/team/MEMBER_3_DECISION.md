# Member 3 — Decision

Read first: [CONTRIBUTING.md](CONTRIBUTING.md)

## You own
- `services/decision/`
- `frontend/src/settlement/`

## Do not edit
- `main` directly
- Any folder outside the two above (except UI edits — see CONTRIBUTING.md)
- `contracts/` without approval from all members

## API
| Endpoint | Input | Output |
|---|---|---|
| `POST /decide` | Damage + policy terms + insurance type + fault info | Who pays, renter share, insurer share, clause ref |
| `POST /estimate` | Damage (part, type, severity) | Repair cost range (SAR) |
| `POST /fees` | Contract + request (extend / early return / late return) | Fee amount + clause ref |

## Tasks
- [ ] `MOCK=true` mode returning `contracts/fixtures/decision/*.json`
- [ ] Rules engine: comprehensive vs third-party, other party at fault (Najm), normal wear, exclusions
- [ ] Unit test for every rule
- [ ] Fee calculator in code (no LLM math)
- [ ] Collect workshop repair quotes
- [ ] Repair-cost regression model + evaluation
- [ ] Dockerfile for the service
- [ ] React: settlement page (each damage, who pays, amount, clause)
- [ ] React: dispute button and flow

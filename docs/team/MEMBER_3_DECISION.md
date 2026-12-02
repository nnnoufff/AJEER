# Member 3 — Decision

Read first: [CONTRIBUTING.md](CONTRIBUTING.md)

## You own
- `backend/decision/`
- `frontend/src/settlement/`, `frontend/src/api/decision.js`

## Do not edit
- `main` directly
- Any file outside the list above (except UI edits — see CONTRIBUTING.md)
- `contracts/ajeer_contracts/` without approval from all members (see CONTRIBUTING.md §3)

## API (routes already wired in `app/main.py`)
| Endpoint | Request | Response | Called by |
|---|---|---|---|
| `POST /decide` | `DecideRequest` | `DecideResponse` | Gateway agent (`decide_liability`), settlement page |
| `POST /estimate` | `EstimateRequest` | `EstimateResponse` | Gateway agent (`estimate_cost`), settlement page |
| `POST /fees` | `FeeRequest` | `FeeResponse` | Gateway agent (`calc_fees`), settlement page |

Models: `contracts/ajeer_contracts/decision.py`. Inputs come from `Damage` (vision) and `PolicyTerms` (policy). `fault` and `najm_report_id` are entered by staff on the settlement page (or `unknown` → staff review).

## Functions to implement
| File | Function | Returns |
|---|---|---|
| `app/core/rules.py` | `decide(req)` | `DecideResponse` (rules R1–R7 in the file header) |
| | `is_normal_wear(req)`, `hits_exclusion(req)` | `bool` |
| | `split_comprehensive(req)`, `split_third_party(req)` | `DecideResponse` |
| `app/core/cost.py` | `load_model(model_path)` | model |
| | `build_features(req)` | feature dict |
| | `estimate(req)` | `EstimateResponse` (min / max SAR) |
| `app/core/fees.py` | `calculate(req)` | `FeeResponse` |
| | `extension_fee`, `early_return_fee`, `late_return_fee` | `FeeResponse` |

No LLM in this service: every amount is computed in code.

## Research before building — verify in the market
- [ ] **Repair prices**: get real quotes from workshops and agency service centers for common damages (scratch, dent, bumper, door, lamp, glass) on 3–4 popular rental models. Record source and date for each
- [ ] **Deductibles**: actual deductible amounts rental offices charge under comprehensive insurance
- [ ] **Third-party only**: what offices charge renters for their own car's damage when insurance is third-party only
- [ ] **Fees**: real extension, late-return (per hour / per day), and early-return rules from 3–5 offices
- [ ] **Najm**: how fault percentage in a Najm report changes who pays; what happens with no report
- [ ] **Normal wear**: what offices treat as wear and never charge
- [ ] Confirm every rule R1–R7 against these findings before coding it; change the rules if the market says otherwise

## Tasks
- [ ] Rules engine + one unit test per rule
- [ ] Fee calculator + tests
- [ ] Repair-cost dataset from collected quotes; regression model + evaluation (MAE)
- [ ] Unit tests for your `app/core/` functions in `tests/test_core.py`; `tests/test_api.py` must keep passing
- [ ] React: settlement page with dispute button (`Settlement.jsx`)

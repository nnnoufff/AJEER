# Member 3 (Hassan) — Decision and search

Read first: [CONTRIBUTING.md](CONTRIBUTING.md)

## You own
- `backend/decision/`
- `frontend/src/search/`, `frontend/src/settlement/`, `frontend/src/api/decision.js`

## Do not edit
- `main` directly
- Any file outside the list above (except UI edits — see CONTRIBUTING.md)
- `contracts/ajeer_contracts/` without approval from all members (see CONTRIBUTING.md §3)

## Your role
Anything with a number or a decision: who pays for a damage and the most the contract lets the office charge,
the fees, and the car search across offices by dates and budget. No LLM and no ML in this service: every amount
is computed in code from the office's policy, or from a repair cost the office entered.

**AJEER never estimates a repair cost.** The office enters it at review (workshop invoice or quote) and the gateway
sends it to `/decide` as `repair_cost_sar`. Najm, Taqdeer and accidents are out of scope; the repair-cost model is removed.

## API (routes already wired in `app/main.py`)
| Endpoint | Request | Response | Called by |
|---|---|---|---|
| `POST /decide` | `DecideRequest` (damage, office terms, `driver_listed`, `repair_cost_sar`) | `DecideResponse` (payer, rule, `renter_cap_sar`, `renter_amount_sar`, clause) | Gateway: return report review + agent (`decide_liability`) |
| `POST /fees` | `FeeRequest` | `FeeResponse` | Gateway: return report (late, fuel, extra km) + agent (`calc_fees`) |
| `POST /search` | `CarSearchRequest` (filters, cars, bookings, each office's terms) | `CarSearchResponse` (offers cheapest first, `alternatives`) | Gateway `GET /cars/search` + agent (`search_cars`) |

Models: `contracts/ajeer_contracts/decision.py` (and `Car` in `common.py`). Inputs come from `Damage` (vision) and `PolicyTerms` (policy).

**What the gateway sends to `/decide`:** only damages that can be charged (`new` or office-`confirmed`, on a `verified` photo).
`needs_confirmation`, `rejected` and tampered photos never reach `/decide`. Without a repair cost yet, return `renter_cap_sar`
(the deductible, or `None` = full cost) and leave `renter_amount_sar` empty: the agent uses this to tell a renter the most they can pay.

## Functions to implement
| File | Function | Returns |
|---|---|---|
| `app/core/rules.py` | `decide(req)` | `DecideResponse` (rules R1–R5 in the file header) |
| | `is_normal_wear(req)`, `hits_exclusion(req)` | `bool` |
| | `split_comprehensive(req)`, `split_third_party(req)` | `DecideResponse` |
| `app/core/fees.py` | `calculate(req)` | `FeeResponse` |
| | `extension_fee`, `early_return_fee`, `late_return_fee`, `fuel_fee`, `extra_km_fee` | `FeeResponse` |
| `app/core/search.py` | `search(req)` | `CarSearchResponse` |
| | `is_available(car_id, bookings, start_at, end_at)` | `bool` |
| | `rental_days(start_at, end_at)` | `int` |

## The five rules
| Rule | When | Payer | Renter pays |
|---|---|---|---|
| R1 | damage was there at pickup | office | 0 |
| R2 | normal wear | office | 0 |
| R3 | contract breach (unlisted driver, off-road, outside KSA) | renter | full repair cost |
| R4 | comprehensive insurance | renter + insurer | `min(repair cost, deductible)`; insurer the rest |
| R5 | third-party insurance only | renter | full repair cost |

## Research before building — verify in the market
- [ ] **Deductibles**: actual deductible amounts rental offices charge under comprehensive insurance
- [ ] **Third-party only**: what offices charge renters for their own car's damage
- [ ] **Fees**: real extension, late-return (per hour / per day, grace period), early-return, fuel and km rules from 3–5 offices
- [ ] **Normal wear**: what offices treat as wear and never charge
- [ ] **Search**: how renters choose (price, insurance type, deductible, office rating) → ranking and what the card shows
- [ ] Confirm every rule R1–R5 against these findings before coding it; change the rules if the market says otherwise

## Tasks
- [ ] Rules engine + one unit test per rule (`tests/test_core.py`)
- [ ] Fee calculator + tests (late return counts from `end_at` to the office's `received_at`)
- [ ] Search: availability from bookings (no double booking), budget, alternatives + tests
- [ ] `tests/test_api.py` must keep passing
- [ ] React: search and compare offices (`search/CarSearch.jsx`): filters (city, dates, category, daily budget), offers with office, insurance and deductible; alternatives when nothing fits. API: `searchCars()` in `src/api/gateway.js`. Screen built in demo mode (demo store): connect it to `searchCars()`
- [ ] React: car details (`search/CarDetails.jsx`): photos, price, the office's terms summary (`getTerms(companyId)`), "احجز" → `/checkout/:carId`
- [ ] React: return report (`settlement/Settlement.jsx`, route `/report/:rentalId`) from `getReport(rentalId)`: each damage with photos, status, clause, the repair cost the office entered and the renter's amount; fees; total. Status: بانتظار مراجعة المكتب / بانتظار موافقتك / معترض عليه / مقفل. Renter: pay (`pay(rentalId, 'return_report')`) or dispute with a reason (`disputeReport`). Every amount opens its clause. Screen built in demo mode (demo store): connect it to the API calls above

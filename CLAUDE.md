# AJEER — rules for AI assistants

Read `README.md` (system design, statuses, endpoints) and `docs/team/CONTRIBUTING.md` first.

## Language
- Code, comments, commits and docs: English. UI text: Arabic (Gulf-friendly, clear), full RTL.

## Ownership
- Work only in the folders of the member you are helping (table in `CONTRIBUTING.md` §2).
- `contracts/ajeer_contracts/` changes need a PR approved by all four members; update the fixture and tests in the same PR.
- Never push to `main`; never merge a PR yourself.

## Design decisions (from the system design review)
- **One company, many branches.** The policy is per company (`company_id`, e.g. `CO-01`); a rental has `company_id` and `branch_id`.
  The policy service still names the key `office_id` until Member 2 renames it: pass the company id.
- **All external integrations live in the gateway** (`backend/gateway/app/integrations/`): Najm, Taqdeer, Tajeer.
  All are mocked with fixed responses through the interface a real integration would use. Never call a real API.
- **Statuses** (enums in `contracts/ajeer_contracts/gateway.py`, moves in `backend/gateway/app/lifecycle.py`):
  - Rental: `contracted` (Tajeer number) → `active` (renter acknowledged pickup report) → `returned` → `closed` (closed in Tajeer)
  - Claim: `awaiting_najm` → `awaiting_taqdeer` → `awaiting_staff_review` → `staff_approved` → `closed` | `disputed`
  - Damage: `new`, `pre_existing`, `needs_confirmation` → `confirmed` | `rejected`. `needs_confirmation` is never charged.
  - Photo: `verified` | `tampered` (hash check). Tampered photos are logged and excluded from charging.
  - Car: `available`, `rented`, `maintenance`. Availability for dates is computed from bookings, never stored.
- **Fault from Najm:** 0% → `other_party` (renter pays nothing, Taqdeer amount goes to the other party's insurer),
  100% → `renter`, anything else → `unknown` (staff review). No traffic accident → Najm is skipped.
- **Ask AJEER:** `ChatRequest` has `company_id` and an optional `rental_id`. No rental → company policy only.
  A scratch photo during the rental gets a preliminary range and the cited clause, informational only:
  the agent never opens a claim. A formal in-rental incident report is out of scope.
- The LLM never computes money or decides liability: tools (decision service) do. Every answer cites a clause or sets `needs_staff`.

## Facts
- Violation numbers and SAR fines come from a news report of the regulation amendment, not the official text: present them as unverified.
- "TGA mandates digital technical-condition documentation" is an unverified assumption for the pitch.
- All numbers and clauses in fixtures and UI are examples (sample policy: comprehensive, deductible 2,000 SAR, daily rate 180 SAR).

## Never
- Commit data, weights, photos, `.env`, keys, or `frontend/public/models/` (the 3D car is a Toyota/Lexus asset, demo only).
- Use TGA, Najm or Tajeer logos or brand colors.

## Frontend
- Shared UI: `frontend/src/ui/` (theme tokens in `theme.css`; import components from `src/ui/index.js`).
- Arabic, RTL, WCAG AA contrast, 44px touch targets, respect `prefers-reduced-motion`.
- Before saying a UI change is done: `npm run build`, and check the pages at 1440px and 390px.

## Checks
```bash
cd contracts && pytest -q
cd backend/<service> && MOCK=true pytest -q
cd frontend && npm run build
```

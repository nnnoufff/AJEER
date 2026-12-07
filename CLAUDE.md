# AJEER — rules for AI assistants

Read `README.md` (system design, statuses, endpoints) and `docs/team/CONTRIBUTING.md` first.

## Language
- Code, comments, commits and docs: English. UI text: Arabic (Gulf-friendly, clear), full RTL.

## Ownership
- Work only in the folders of the member you are helping (table in `CONTRIBUTING.md` §2).
- `contracts/ajeer_contracts/` changes need a PR approved by all four members; update the fixture and tests in the same PR.
- Never push to `main`; never merge a PR yourself.

## Design decisions (from the system design review)
- **Marketplace.** Many rental offices (`company_id`: `CO-01`..`CO-03` in fixtures), each with its own cars and its own policy.
  No branches. Two account types: `renter` and `office` (an office user has a `company_id`).
- **Out of scope:** Najm, Taqdeer, traffic accidents, and any repair-cost estimate. AJEER never estimates a repair cost:
  the office enters it at review (workshop invoice or quote); the decision rules cap the renter's share by the contract.
- **External integrations live in the gateway** (`backend/gateway/app/integrations/`): Tajeer and the payment provider.
  Both are mocked with fixed responses through the interface a real integration would use. Never call a real API.
- **Statuses** (enums in `contracts/ajeer_contracts/gateway.py` and `common.py`, moves in `backend/gateway/app/lifecycle.py`):
  - Rental: `requested` (paid, waiting for the office) → `contracted` (office accepted, Tajeer) | `rejected` (refund)
    → `active` (renter acknowledged pickup report) → `returned` (office received the car) → `closed`
  - Return report: `awaiting_office_review` → `awaiting_renter` → `closed` (paid) | `disputed`; total 0 → `closed` at approval
  - Damage: `new`, `pre_existing`, `needs_confirmation` → `confirmed` | `rejected`. `needs_confirmation` is never charged.
    A confirmed damage needs `repair_cost_sar`.
  - Photo: `verified` | `tampered` (hash check). Tampered photos are logged and excluded from charging.
  - Car: `available`, `rented`, `awaiting_review`, `maintenance`. Availability for dates is computed from bookings, never stored.
  - Payment: `pending`, `paid`, `failed`, `refunded`. No deposit in the MVP.
- **Liability rules (decision):** pre-existing / normal wear → office · contract breach → renter full cost ·
  comprehensive → `min(repair cost, deductible)` · third party → renter full cost.
- **Photos:** pickup and return use the same 8 guided views. A retake prompt for unclear photos is later.
- **Ask AJEER:** text or voice (speech-to-text in the browser). `ChatRequest.company_id` and `rental_id` are optional:
  none → marketplace search (budget, dates) across offices. The agent returns offers and a `booking_draft`; it never books
  (the renter presses confirm). A scratch photo during the rental gets the contract cap and the clause, information only.
- The LLM never computes money or decides liability: tools (decision service) do. Every policy answer cites a clause or sets `needs_staff`.

## Facts
- Violation numbers and SAR fines come from a news report of the regulation amendment, not the official text: present them as unverified.
- "TGA mandates digital technical-condition documentation" is an unverified assumption for the pitch.
- All offices, numbers and clauses in fixtures and UI are examples (demo office CO-01: comprehensive, deductible 2,000 SAR, daily rate 180 SAR).
- Do not put real office names or logos in the UI without the office's written permission.
- Claim that offices are interested only if they said so; keep their message or letter as evidence.

## Never
- Commit data, weights, photos, `.env` or keys. The 3D car (`frontend/public/models/lx700h.glb`) is the one exception: its
  author (parsaBABALOO) allowed its use on the site if he is credited under the car. Keep his reply as evidence; never
  remove the credit, and never imply AJEER is linked to Lexus or Toyota.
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

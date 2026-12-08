# Decision research — what the rules and fees are based on (Hassan)

Checked on 2026-12-07 against the Transport General Authority (TGA) regulation and public terms of offices
that operate in Saudi Arabia. Re-check before the office visits; ask each office for its own contract.

## 1. The binding source: the TGA regulation and the unified contract

- Every car rental contract in KSA is the **unified electronic contract** issued through Tajeer (mandatory since 2021–2022).
  Offices cannot add paper terms (promissory notes, cheques) outside it.
- **اللائحة المنظمة لنشاط تأجير السيارات ووسطاء التأجير** (Minister's decision 120/41/1, 7/5/1441, with later amendments)
  sets the rules the contract follows. Relevant points:

| Topic | What the regulation says | Used in |
|---|---|---|
| Late return (Art. 35 of 4801; Art. 26 of the replaced 1540) | Up to **4 hours** late: `((daily rate × late hours) / 24) × 2`. Any part of an hour counts as a full hour. Over 4 hours without an agreed extension: **100% of the daily rate** on top of the agreed rent. The contract also states the allowed late hours (grace). | `fees.late_return_fee` |
| Minimum rental | One day (24 hours). | `search.rental_days` (rounds up, minimum 1) |
| Contract contents (Art. 31) | Insurance policy number and expiry, **coverage type (comprehensive or third party)** and the **deductible (نسبة التحمل)**, allowed area, allowed late hours, early-return policy. | `PolicyTerms` fields; R4/R5 |
| Renter's costs (Art. 46) | Rent for the period and any extension; the **deductible**; fuel; damage from misuse; **accident damage the insurance does not cover**; fines; lost or replaced parts; oil change if the contract distance is exceeded; late delivery. | R3, R4, R5, fees |
| Condition at return | The renter returns the car **in the same condition** it was rented, with all its equipment. | R1, R2 (see below) |

## 2. Market check (public terms of offices in KSA)

| Item | Finding |
|---|---|
| Deductible (comprehensive) | Enterprise KSA: 1,500 SAR with a police report. National KSA: 2,000 SAR for most categories, 3,000 SAR (mid-size SUV, full-size sedan/SUV, van), 4,000 SAR (premium/luxury). Our sample offices (1,500 / 2,000) are in range. Deductible can depend on **car category**: `PolicyTerms.deductible_sar` is one value per office today. |
| Missing police report | Enterprise: no police report → the protection is void and the renter pays the full damage. Out of AJEER scope (accidents), but it is a reason an office may set `needs_staff`. |
| Breach | Off-road use, leaving KSA without permission, unlisted drivers invalidate the cover (Enterprise, Europcar). Enterprise charges a 5,000 SAR penalty for unauthorised cross-border travel. → R3 full cost. |
| Early return | Europcar, Enterprise and Sixt KSA: **no refund** for unused days. Matches `early_return_refund: false` in the samples. |
| Late return | Europcar KSA quotes the same TGA formula (4 hours max, ×2). |
| Fuel | Full-to-full. Enterprise KSA: 20 SAR (¾ tank) / 40 SAR (½ tank) + VAT. Europcar: litres at the KSA price + a service charge. Per-eighth pricing (our samples: 15–20 SAR) is a reasonable model; confirm per office. |
| Normal wear | **No TGA definition and no wear exemption** in the unified contract. Abroad, Enterprise uses a size gauge ("damage evaluator"): dents/scratches smaller than its circles are not charged. Our `Damage` has a pixel bbox, not a real size, so a size rule is not possible yet. |
| Insurance type | One guide says KSA rentals carry comprehensive insurance; the contract still lets offices state "third party". **Ask the offices** how common third-party-only is. |

## 3. What changed in the code

- **Late fee** now follows Art. 35 (4801) (was: per-hour price capped at one day). `late_fee_per_hour_sar` is no longer used.
  Delays over 24 hours: each full 24 hours = one day, the rest follows the same two steps (our reading; confirm).
- **Normal wear (R2)**: the set is **empty**. A new minor scratch is chargeable unless the office rejects it at review.
  Add pairs to `NORMAL_WEAR` in `rules.py` only if an office's contract defines wear.
- R1, R3, R4, R5 unchanged; they match Art. 46 and the market terms.

## 4. For the team

- **Raghad** — sample clauses in `contracts/fixtures/policy/terms/` say "30 SAR per hour, max one day" for late return.
  That conflicts with Art. 35. Suggest replacing them with the regulation's wording. Also consider a `late_grace_hours`
  field (the contract states allowed late hours) and a per-category deductible.
- **Nouf** — `frontend/src/demo/logic.js` `fees()` still uses `hours × lateFeeHour` (capped at the car's price).
  To match decision, replace the late line with:
  ```js
  const lateH = Math.ceil((new Date(ret.receivedAt) - new Date(booking.end)) / HOUR)
  if (lateH > 0) {
    const d = Math.floor(lateH / 24), r = lateH % 24
    const amount = d * car.price + (r === 0 ? 0 : r <= 4 ? (car.price * r / 24) * 2 : car.price)
    out.push({ id: 'late', label: `تأخير ${lateH} ${lateH === 1 ? 'ساعة' : lateH === 2 ? 'ساعتين' : 'ساعات'}`, amount, clause: terms.clauses.late })
  }
  ```
- **Contract gaps (need all four members):**
  1. `CarSearchRequest` has no office names → offers carry `company_id` in `company_name`. The search page fills the
     name from `GET /companies`. Proposal: add `companies: dict[str, Company]` to the request.
  2. `FeeRequest` has no car daily rate → extension and late fees use `terms.daily_rate_sar`, but each car has its own
     `daily_rate_sar`. Proposal: add `daily_rate_sar: float | None` to `FeeRequest` (the gateway sends the car's rate).
  3. Off-road use and driving outside KSA cannot reach R3: `DecideRequest` only has `driver_listed`.

## Sources
- TGA, اللائحة المنظمة لنشاط تأجير السيارات ووسطاء التأجير: https://www.tga.gov.sa/Regulations/Regulation/1540
- Umm Al-Qura, amendment 1/293 (1446): https://www.uqn.gov.sa/details?p=27032
- Unified contract, renter's costs (Art. 31, 46): https://bynh.sa/?p=6338
- Okaz, unified contract and Tajeer: https://www.okaz.com.sa/economy/saudi/2198391
- Enterprise KSA (Yanbu): https://enterprise.co.uk/en/car-hire-locations/sa/yanbu-kun3.html
- Enterprise KSA (Gharnata): https://www.enterprise.com/en/car-rental-locations/sa/gharnata-kuev.html
- National KSA (Yanbu airport): https://nationalcar.ca/en/car-rental-locations/sa/yanbu-airport-kung.html
- Europcar KSA terms: https://www.europcar.ie/files/live/sites/Europcar/files/Conf_email_attachment/CGL_EN_SA.pdf
- Sixt KSA: https://www.sixt.com/rental-information/sa/car/
- Enterprise damage evaluator: https://www.enterprise.com/en/car-rental-faqs/uk-general/what-happens-if-the-car-is-damaged.html

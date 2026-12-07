# TGA rules in AJEER's scope — what the system covers

Source: TGA, **اللائحة التنفيذية لنشاط تأجير السيارات الخاصة ونشاط الوساطة في تأجير السيارات الخاصة**
(tga.gov.sa/ar/regulations/regulation/4801). It governs rental offices and rental brokers, so it is the rule for every
office on AJEER (scope `REG-TGA-PRIVATE`, the agent's `search_tga_rules`).
The apps regulation (4788, scope `REG-TGA-APPS`) is indexed too but not used for office answers: it is for companies
that rent only through an app and forbids operating from an office (Art. 35 of 4788).

The old link `/Regulations/Regulation/1540` ("اللائحة المنظمة لنشاط تأجير السيارات ووسطاء التأجير") no longer exists.
Its late-fee article (Art. 26) is **Art. 35** in 4801, with the same formula.

Getting the text: the regulation page holds the article text (`scripts` not needed: the HTML has it). Save it as plain
text under `data/raw/policy/REG-TGA-PRIVATE/tga_regulation/` (git-ignored) and index it with the label
`لائحة تأجير السيارات الخاصة`, so citations read "لائحة تأجير السيارات الخاصة، المادة 35".

| Article | Rule | In AJEER |
|---|---|---|
| 31 | Contract lists insurance type and deductible | Office terms; shown on the car page and at checkout |
| 31 | Odometer reading and allowed km | **Added:** odometer at pickup |
| 31 | Fuel type and amount, refuel policy | **Added:** fuel reading at pickup |
| 31 | Condition of the car, inside and out, at pickup | 8 guided photos, locked with a hash |
| 31 | Extension: possible or not, notice needed | Office terms (`extension_notice_hours`); agent answers |
| 31 | Allowed late hours (grace) | **Missing in the terms** — Member 2/3: add `late_grace_hours` |
| 31, 35 | Early return policy | `calc_fees(early_return)` when the office's terms give one |
| 34 | Extension needs the office's approval before the end | Agent says the office confirms; **added:** extension request |
| 35 | Late fee: ≤4 h → (daily × hours / 24) × 2, any part of an hour = 1 h; >4 h → 100% of a day | Decision `/fees` (`late_return`) |
| 40 | Office bears consumable parts, towing a broken car, oil change within the contract km — unless misuse is proven | Agent answers from the article; liability rule "normal wear → office" |
| 40 | Not less than a quarter tank at handover | **Added:** pickup warns below 2/8 |
| 40 | No charge that is not in the contract | Decision charges only contract items |
| 42 | Insurance type and deductible disclosed in the contract, renter signs | **Added:** checkout shows both and asks the renter to accept |
| 45, 46 | Renter returns the car in the same state; pays deductible, misuse damage, fuel, fines | Liability rules R1–R5 |
| 47 | Online booking: clear price and cancellation policy, renter acknowledges both before booking | **Added:** acknowledgement at checkout |
| 47 | Booking reference number | Rental id shown as the booking number |
| 47 | Refund when the booking is cancelled or not carried out | Office reject → refund; **added:** renter cancel before acceptance → refund |
| 47 | Check the renter meets Art. 39 (valid ID, licence) before booking | **Missing:** licence expiry not collected (later) |
| 33 | Clearance (مخالصة) when nothing is owed | Closed report = clearance; a printable copy is later |
| 56 | Dispute on damage → assessed by an appraiser accredited by the Saudi Authority for Accredited Valuers (تقييم); the party at fault pays the report | **Added:** dispute screen and agent say this. AJEER never estimates a repair cost |

Out of scope: licensing, operating cards, hourly rental with a driver, penalties against offices (the violation tables
are indexed separately as `REG-TGA-VIOL-*`, numbers unverified).

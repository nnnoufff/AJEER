"""Car search across offices — Member 3. Plain code.

Input: the cars, their bookings and each office's terms (sent by the gateway).
  1. available = not in maintenance and no booking overlapping [start_at, end_at]
  2. filter by city and category
  3. within_budget = daily_rate_sar <= max_daily_rate_sar (no budget -> all within)
  4. offers within budget, cheapest first
  5. none within budget / category -> alternatives=True: same category over budget first,
     then other categories within budget, cheapest first
total_sar = days x daily_rate_sar; insurance_type and deductible_sar come from the office's terms.

Notes on the current contract:
  - City: Car has no city, so the gateway filters by city before calling (db.search_inputs). Not repeated here.
  - company_name: CarSearchRequest carries no office names, so offers carry the company_id until the
    contract adds names (needs all four members). A car whose office has no terms is skipped:
    its insurance cannot be shown.
  - The gateway sends only bookings that block the car (requested, contracted, active).
"""

import math
from datetime import datetime

from ajeer_contracts.common import Car, CarStatus
from ajeer_contracts.decision import Booking, CarOffer, CarSearchRequest, CarSearchResponse

MAX_ALTERNATIVES = 6


def search(req: CarSearchRequest) -> CarSearchResponse:
    f = req.filters
    days = rental_days(f.start_at, f.end_at)
    open_cars = [
        c for c in req.cars
        if c.status != CarStatus.maintenance
        and c.company_id in req.terms
        and is_available(c.car_id, req.bookings, f.start_at, f.end_at)
    ]

    def in_category(c: Car) -> bool:
        return f.category is None or c.category == f.category

    def in_budget(c: Car) -> bool:
        return f.max_daily_rate_sar is None or c.daily_rate_sar <= f.max_daily_rate_sar

    def offer(c: Car) -> CarOffer:
        t = req.terms[c.company_id]
        return CarOffer(
            car=c,
            company_name=c.company_id,
            days=days,
            total_sar=round(days * c.daily_rate_sar, 2),
            insurance_type=t.insurance_type,
            deductible_sar=t.deductible_sar,
            within_budget=in_budget(c),
        )

    def cheapest(cars: list[Car]) -> list[Car]:
        return sorted(cars, key=lambda c: (c.daily_rate_sar, c.car_id))

    matches = cheapest([c for c in open_cars if in_category(c) and in_budget(c)])
    if matches:
        return CarSearchResponse(offers=[offer(c) for c in matches], alternatives=False)

    # Nothing fits: same category over budget first, then other categories within budget.
    same_category = cheapest([c for c in open_cars if in_category(c)])
    other_in_budget = cheapest([c for c in open_cars if not in_category(c) and in_budget(c)])
    alts = (same_category + other_in_budget)[:MAX_ALTERNATIVES]
    return CarSearchResponse(offers=[offer(c) for c in alts], alternatives=bool(alts))


def is_available(car_id: str, bookings: list[Booking], start_at: datetime, end_at: datetime) -> bool:
    """True when no booking of the car overlaps [start_at, end_at].
    Back-to-back is allowed: a booking ending exactly at start_at does not overlap."""
    return not any(b.car_id == car_id and b.start_at < end_at and b.end_at > start_at for b in bookings)


def rental_days(start_at: datetime, end_at: datetime) -> int:
    """Whole days, rounded up, at least 1."""
    seconds = (end_at - start_at).total_seconds()
    return max(1, math.ceil(seconds / 86400))

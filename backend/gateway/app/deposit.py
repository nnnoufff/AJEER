"""Suggested security deposit for a booking request.

The MVP holds no deposit yet (README roadmap), so this is advice for the office, never a charge:
  base amount by car class  ->  moved by the renter's reputation level  ->  rounded to 50 SAR.
Rules, not a model, so the office can be told why. The office decides the amount; the slider range is min..max.
"""

from ajeer_contracts.common import CarCategory
from ajeer_contracts.gateway import DepositSuggestion, ReputationLevel
from . import db, reputation

BASE_SAR = {CarCategory.sedan: 1500, CarCategory.family: 2000, CarCategory.suv: 3000}  # defaults, adjust per office
ADJUST_PCT = {ReputationLevel.trusted: -30, ReputationLevel.new: 0, ReputationLevel.watch: 50}
RANGE = (0.5, 2.0)  # slider: half of the base up to double
STEP = 50


def _round(x: float) -> int:
    return int(round(x / STEP)) * STEP


def suggest(rental_id: str, renter_id: str, category: CarCategory, level: ReputationLevel) -> DepositSuggestion:
    base = BASE_SAR[category]
    pct = ADJUST_PCT[level]
    suggested = _round(base * (100 + pct) / 100)
    return DepositSuggestion(
        rental_id=rental_id, renter_id=renter_id, category=category, level=level, base_sar=base, adjustment_pct=pct,
        adjustment_sar=suggested - base, suggested_sar=suggested, min_sar=_round(base * RANGE[0]), max_sar=_round(base * RANGE[1]),
    )


def for_rental(rental_id: str) -> DepositSuggestion:
    rental = db.get_rental(rental_id)
    car = db.get_car(rental.car_id)
    rep = reputation.renter_reputation(rental.renter_id)
    return suggest(rental_id, rental.renter_id, car.category, rep.level)

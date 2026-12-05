"""PostgreSQL access — Member 4.

Tables: users, cars, rentals (bookings), photos, claims, claim_damages, audit_log.
Car availability for dates is computed from rentals (bookings); it is not stored on the car.
"""

from datetime import datetime

from ajeer_contracts.gateway import CarCategory, CarsResponse, Rental, RentalStatus


def init_db() -> None:
    raise NotImplementedError


def available_cars(company_id: str, start_at: datetime, end_at: datetime, category: CarCategory | None) -> CarsResponse:
    """Cars not in maintenance with no rental overlapping [start_at, end_at].
    No match in the category -> alternatives (same category, then lowest price, then nearest branch)."""
    raise NotImplementedError


def create_rental(rental: Rental) -> Rental:
    """Insert the booking, call integrations.tajeer.create_contract, store tajeer_contract_no -> contracted."""
    raise NotImplementedError


def get_rental(rental_id: str) -> Rental:
    raise NotImplementedError


def set_rental_status(rental_id: str, status: RentalStatus) -> Rental:
    """Uses lifecycle.next_rental_status, so only allowed moves are stored."""
    raise NotImplementedError


def close_rental(rental_id: str) -> Rental:
    """Claim must be closed (or none). Call integrations.tajeer.close_contract, then -> closed."""
    raise NotImplementedError

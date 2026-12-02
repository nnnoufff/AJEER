"""PostgreSQL access — Member 4. Tables: users, rentals, photos, damages, claims, audit_log."""

from ajeer_contracts.gateway import Rental


def init_db() -> None:
    raise NotImplementedError


def create_rental(rental: Rental) -> Rental:
    raise NotImplementedError


def get_rental(rental_id: str) -> Rental:
    raise NotImplementedError

"""PostgreSQL access — Member 4.

Tables: companies, users (role renter | office, company_id for office), cars, rentals (bookings),
photos, return_reports, report_damages, payments, audit_log.
Car availability for dates is computed from rentals (bookings); it is not stored on the car.
"""

from datetime import datetime

from ajeer_contracts.common import Car, CarStatus, Company
from ajeer_contracts.decision import Booking
from ajeer_contracts.gateway import BookingRequest, OfficeDashboard, Rental, RentalStatus, ReturnRequest


def init_db() -> None:
    raise NotImplementedError


# Companies and cars
def list_companies() -> list[Company]:
    raise NotImplementedError


def company_cars(company_id: str) -> list[Car]:
    raise NotImplementedError


def add_car(company_id: str, car: Car) -> Car:
    raise NotImplementedError


def set_car_status(car_id: str, status: CarStatus) -> Car:
    raise NotImplementedError


def search_inputs(start_at: datetime, end_at: datetime, city: str | None) -> tuple[list[Car], list[Booking]]:
    """Cars not in maintenance (in the city if given) and their bookings overlapping [start_at, end_at].
    The ranking and the budget logic are in decision /search (Member 3), not here."""
    raise NotImplementedError


# Rentals
def create_rental(renter_id: str, req: BookingRequest) -> Rental:
    """Insert the booking as requested, total = days x the car's daily rate."""
    raise NotImplementedError


def get_rental(rental_id: str) -> Rental:
    raise NotImplementedError


def renter_rentals(renter_id: str) -> list[Rental]:
    raise NotImplementedError


def company_rentals(company_id: str, status: RentalStatus | None = None) -> list[Rental]:
    raise NotImplementedError


def set_rental_status(rental_id: str, status: RentalStatus) -> Rental:
    """Uses lifecycle.move_rental, so only allowed moves are stored."""
    raise NotImplementedError


def accept_rental(rental_id: str) -> Rental:
    """requested -> contracted: integrations.tajeer.create_contract, store tajeer_contract_no."""
    raise NotImplementedError


def reject_rental(rental_id: str) -> Rental:
    """requested -> rejected: integrations.payment.refund for the booking payment."""
    raise NotImplementedError


def save_return_readings(rental_id: str, req: ReturnRequest) -> Rental:
    """Renter finished the 8 return photos: store odometer and fuel. Status stays active until the office receives."""
    raise NotImplementedError


def dashboard(company_id: str, day: datetime) -> OfficeDashboard:
    """Pickups and returns of the day, requests, returned rentals waiting for review, fleet counts."""
    raise NotImplementedError

"""Najm (traffic accident reports) — MOCKED adapter.

Used only when the claim has a traffic accident. With no accident, Najm is skipped.
"""

from pydantic import BaseModel, Field


class NajmReport(BaseModel):
    report_id: str
    renter_fault_percent: int = Field(ge=0, le=100)


def get_report(rental_id: str, accident_ref: str) -> NajmReport:
    """Fixed response: the renter is 0% at fault (the other party caused the accident)."""
    return NajmReport(report_id=f"NJ-MOCK-{rental_id}", renter_fault_percent=0)

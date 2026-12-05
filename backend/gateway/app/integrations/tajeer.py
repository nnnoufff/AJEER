"""Tajeer (TGA unified rental contracts) — MOCKED adapter.

The contract is created when the office accepts a booking (rental -> contracted)
and closed at the end, after the return report is closed (rental -> closed).
Real access needs a commercial registration with car rental activity and a TGA licence (roadmap).
"""

from pydantic import BaseModel


class TajeerContract(BaseModel):
    contract_no: str
    closed: bool = False


def create_contract(rental_id: str) -> TajeerContract:
    """Fixed response: a mock contract number."""
    return TajeerContract(contract_no=f"TJ-MOCK-{rental_id.split('-')[-1].zfill(6)}")


def close_contract(contract_no: str) -> TajeerContract:
    """Fixed response: the contract is closed."""
    return TajeerContract(contract_no=contract_no, closed=True)

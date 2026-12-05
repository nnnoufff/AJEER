"""Tajeer (TGA electronic rental contracts) — MOCKED adapter.

The contract is created in Tajeer when a rental is booked (rental -> contracted)
and closed in Tajeer at the end (then AJEER sets the rental to closed).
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

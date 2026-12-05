"""Taqdeer (damage assessment amount) — MOCKED adapter."""

from pydantic import BaseModel, Field


class TaqdeerAssessment(BaseModel):
    assessment_id: str
    amount_sar: float = Field(ge=0)


def get_assessment(claim_id: str, damage_ids: list[str]) -> TaqdeerAssessment:
    """Fixed response for the sample claim. When the renter is 0% at fault,
    this amount goes to the other party's insurer and the renter pays nothing."""
    return TaqdeerAssessment(assessment_id=f"TQ-MOCK-{claim_id}", amount_sar=2200)

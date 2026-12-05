"""Payment provider — MOCKED adapter.

Charges always succeed and refunds always succeed. No card data ever reaches AJEER:
a real provider would use its hosted payment page and return only a reference.
"""

from pydantic import BaseModel, Field


class ProviderResult(BaseModel):
    provider_ref: str
    amount_sar: float = Field(ge=0)
    ok: bool = True


def charge(rental_id: str, amount_sar: float) -> ProviderResult:
    """Fixed response: the charge succeeded."""
    return ProviderResult(provider_ref=f"PAY-MOCK-{rental_id.split('-')[-1].zfill(6)}", amount_sar=amount_sar)


def refund(provider_ref: str, amount_sar: float) -> ProviderResult:
    """Fixed response: the refund succeeded."""
    return ProviderResult(provider_ref=f"{provider_ref}-REFUND", amount_sar=amount_sar)

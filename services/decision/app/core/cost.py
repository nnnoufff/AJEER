"""Repair cost estimation — Member 3."""

from ajeer_contracts.decision import EstimateRequest, EstimateResponse


def load_model(model_path: str):
    """Load the trained repair-cost regression model."""
    raise NotImplementedError


def build_features(req: EstimateRequest) -> dict:
    """Turn damage + car info into model features (part, type, severity, size, make, year)."""
    raise NotImplementedError


def estimate(req: EstimateRequest) -> EstimateResponse:
    """Return a cost range (min, max) in SAR."""
    raise NotImplementedError

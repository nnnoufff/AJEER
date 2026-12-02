"""Fee calculator — Member 3. Plain code, values come from PolicyTerms."""

from ajeer_contracts.decision import FeeRequest, FeeResponse


def calculate(req: FeeRequest) -> FeeResponse:
    """Dispatch on req.kind."""
    raise NotImplementedError


def extension_fee(req: FeeRequest) -> FeeResponse:
    raise NotImplementedError


def early_return_fee(req: FeeRequest) -> FeeResponse:
    raise NotImplementedError


def late_return_fee(req: FeeRequest) -> FeeResponse:
    raise NotImplementedError

"""Accounts and roles — Member 4. Two account types: renter and office (staff of one company)."""

from ajeer_contracts.gateway import LoginRequest, LoginResponse, Role, SignupRequest


def signup(req: SignupRequest) -> LoginResponse:
    """Create the user. role=office also creates the Company (company_name, city) and links the user to it."""
    raise NotImplementedError


def login(req: LoginRequest) -> LoginResponse:
    """Phone + OTP (mocked OTP). Fails if the account's role is not req.role."""
    raise NotImplementedError


def require_role(token: str, role: Role) -> str:
    """Return user_id if the token has the role, else raise 403."""
    raise NotImplementedError


def require_office_of(token: str, company_id: str) -> str:
    """An office user may act only on its own company's cars, bookings and reports."""
    raise NotImplementedError

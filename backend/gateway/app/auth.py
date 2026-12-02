"""Auth and roles — Member 4."""

from ajeer_contracts.gateway import LoginRequest, LoginResponse, Role


def login(req: LoginRequest) -> LoginResponse:
    raise NotImplementedError


def require_role(token: str, role: Role) -> str:
    """Return user_id if the token has the role, else raise 403."""
    raise NotImplementedError

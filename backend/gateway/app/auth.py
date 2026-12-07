"""Accounts and roles — Member 4. Two account types: renter and office (staff of one company).

MVP: phone + password (no OTP yet). The password is stored as a salted PBKDF2-SHA256 hash, never in clear.
The token is a JWT signed with JWT_SECRET: user_id, role and company_id, valid TOKEN_HOURS.
Pages send it as "Authorization: Bearer <token>".
"""

import base64
import hashlib
import hmac
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt

from ajeer_contracts.gateway import LoginRequest, LoginResponse, Role, SignupRequest
from app import db
from app.config import settings

TOKEN_HOURS = 24 * 7
_ITERATIONS = 200_000


class AuthError(Exception):
    """401 (not logged in / bad login) or 403 (logged in, but not allowed)."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code = status, code


@dataclass(frozen=True)
class User:
    user_id: str
    role: Role
    company_id: str | None = None


# ---------- passwords ----------

def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITERATIONS)
    return f"pbkdf2_sha256${_ITERATIONS}${base64.b64encode(salt).decode()}${base64.b64encode(digest).decode()}"


def check_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        _, rounds, salt, digest = stored.split("$")
        got = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.b64decode(salt), int(rounds))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(got, base64.b64decode(digest))


def normalize_phone(phone: str) -> str:
    """Arabic digits -> Latin; spaces and dashes removed; +9665... / 9665... -> 05..."""
    phone = phone.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    phone = "".join(ch for ch in phone if ch.isdigit())
    if phone.startswith("966"):
        phone = "0" + phone[3:]
    return phone


# ---------- tokens ----------

def issue_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    claims = {"sub": user.user_id, "role": user.role.value, "cid": user.company_id,
              "iat": now, "exp": now + timedelta(hours=TOKEN_HOURS)}
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")


def read_token(authorization: str | None) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AuthError(401, "not_logged_in", "log in first")
    try:
        c = jwt.decode(authorization[7:].strip(), settings.jwt_secret, algorithms=["HS256"])
        return User(user_id=c["sub"], role=Role(c["role"]), company_id=c.get("cid"))
    except jwt.ExpiredSignatureError as e:
        raise AuthError(401, "session_expired", "the session expired, log in again") from e
    except (jwt.InvalidTokenError, KeyError, ValueError) as e:
        raise AuthError(401, "invalid_token", "invalid token") from e


def _response(row) -> LoginResponse:
    user = User(row.user_id, Role(row.role), row.company_id)
    return LoginResponse(token=issue_token(user), role=user.role, user_id=user.user_id, name=row.name,
                         company_id=user.company_id)


# ---------- signup and login ----------

def signup(req: SignupRequest) -> LoginResponse:
    """Create the user. role=office also creates the Company (company_name, city) and links the user to it."""
    phone, name = normalize_phone(req.phone), req.name.strip()
    if len(phone) < 9:
        raise db.Conflict("invalid_phone", "enter a valid mobile number")
    if not name:
        raise db.Conflict("name_missing", "enter a name")
    if db.user_by_phone(phone, req.role):
        raise db.Conflict("phone_taken", "an account with this phone already exists")
    company_id = None
    if req.role is Role.office:
        if not (req.company_name or "").strip() or not (req.city or "").strip():
            raise db.Conflict("office_details_missing", "an office account needs the office name and city")
        company_id = db.create_company(req.company_name.strip(), req.city.strip()).company_id
    row = db.create_user(req.role, name, phone, company_id, password_hash=hash_password(req.password))
    return _response(row)


def login(req: LoginRequest) -> LoginResponse:
    """Phone + password. Fails if the account's role is not req.role (one login per portal)."""
    row = db.user_by_phone(normalize_phone(req.phone), req.role)
    if row is None or not check_password(req.password, row.password_hash):
        raise AuthError(401, "invalid_login", "wrong phone number or password")
    return _response(row)


# ---------- guards ----------

def require_role(authorization: str | None, role: Role) -> User:
    """The user if the token has the role, else 401 / 403."""
    user = read_token(authorization)
    if user.role is not role:
        raise AuthError(403, "wrong_role", f"this needs a {role.value} account")
    return user


def require_office_of(authorization: str | None, company_id: str) -> User:
    """An office user may act only on its own company's cars, bookings and reports."""
    user = require_role(authorization, Role.office)
    if user.company_id != company_id:
        raise AuthError(403, "other_office", "this belongs to another office")
    return user


def require_party(authorization: str | None, renter_id: str, company_id: str) -> User:
    """The rental's renter or a user of the rental's office."""
    user = read_token(authorization)
    if (user.role is Role.renter and user.user_id == renter_id) or (user.role is Role.office and user.company_id == company_id):
        return user
    raise AuthError(403, "not_your_rental", "this rental belongs to someone else")

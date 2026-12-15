"""POST /auth/login: check email + password, return a signed token."""

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import select

from app.api.deps import SessionDep
from app.errors import DomainError, ErrorCode
from app.models import User
from app.security import hash_password, verify_password
from app.tokens import create_access_token

router = APIRouter(tags=["auth"])

# Used when the email doesn't exist, so a wrong email takes as long as a wrong password.
_DUMMY_HASH = hash_password("not-a-real-password-only-for-timing")


class LoginIn(BaseModel):
    email: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - token type name, not a secret


@router.post("/auth/login")
def login(body: LoginIn, request: Request, session: SessionDep) -> TokenOut:
    email = body.email.strip().lower()
    user = session.scalar(select(User).where(User.email == email))

    password_ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not user.is_active or not password_ok:
        # Same message for every failure, so attackers can't learn which emails exist.
        raise DomainError(ErrorCode.UNAUTHORIZED, "Incorrect email or password")

    settings = request.app.state.settings
    token = create_access_token(user.email, settings.jwt_secret, settings.jwt_expiry_minutes)
    return TokenOut(access_token=token)

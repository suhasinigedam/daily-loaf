"""Create and read signed login tokens (JWT)."""

from datetime import UTC, datetime, timedelta

import jwt

ALGORITHM = "HS256"


def create_access_token(email: str, secret: str, expires_minutes: int) -> str:
    now = datetime.now(UTC)
    payload = {"sub": email, "iat": now, "exp": now + timedelta(minutes=expires_minutes)}
    return jwt.encode(payload, secret, algorithm=ALGORITHM)


def read_access_token(token: str, secret: str) -> str:
    """Return the email inside a valid token. Raises jwt.PyJWTError if invalid or expired."""
    payload = jwt.decode(token, secret, algorithms=[ALGORITHM], options={"require": ["sub", "exp"]})
    return str(payload["sub"])

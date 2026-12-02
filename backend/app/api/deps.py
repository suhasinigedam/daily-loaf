"""Checks the token on every protected request."""
# get_current_user reads the Authorization header. If it's missing or wrong,
# it raises UNAUTHORIZED,
# and your BE-2 error handler turns that into a 401 JSON response.
# UserDep is a shortcut: any endpoint that takes user:
# UserDep is automatically protected.
# FastAPI runs the check before the endpoint.

from typing import Annotated

from fastapi import Depends, Request

from app.auth import CurrentUser
from app.errors import DomainError, ErrorCode

DEV_TOKEN_PREFIX = "dev:"  # noqa: S105 - a prefix, not a secret


def get_current_user(request: Request) -> CurrentUser:
    # The header looks like:  Authorization: Bearer dev:asha@example.com
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise DomainError(ErrorCode.UNAUTHORIZED, "Not authenticated")

    settings = request.app.state.settings
    if settings.auth_mode == "dev" and token.startswith(DEV_TOKEN_PREFIX):
        username = token.removeprefix(DEV_TOKEN_PREFIX)
        if username:
            return CurrentUser(username=username)

    # Real Cognito tokens are checked here later (AWS step).
    raise DomainError(ErrorCode.UNAUTHORIZED, "Not authenticated")


UserDep = Annotated[CurrentUser, Depends(get_current_user)]

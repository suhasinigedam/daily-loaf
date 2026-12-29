"""Checks the token on every protected request."""
# get_current_user reads the Authorization header. If it's missing or wrong,
# it raises UNAUTHORIZED,
# and your BE-2 error handler turns that into a 401 JSON response.
# UserDep is a shortcut: any endpoint that takes user:
# UserDep is automatically protected.
# FastAPI runs the check before the endpoint.

from typing import Annotated

import jwt
from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import CurrentUser
from app.config import Settings
from app.db import get_session
from app.errors import DomainError, ErrorCode
from app.models import User
from app.search.base import SearchBackend
from app.storage import BillStore
from app.tokens import read_access_token

SessionDep = Annotated[Session, Depends(get_session)]


def get_current_user(request: Request, session: SessionDep) -> CurrentUser:
    # Header looks like:  Authorization: Bearer eyJhbGciOi...
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise DomainError(ErrorCode.UNAUTHORIZED, "Not authenticated")

    try:
        email = read_access_token(token, request.app.state.settings.jwt_secret)
    except jwt.PyJWTError:
        raise DomainError(ErrorCode.UNAUTHORIZED, "Not authenticated") from None

    # Look the user up every time, so a deactivated admin loses access at once.
    user = session.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active:
        raise DomainError(ErrorCode.UNAUTHORIZED, "Not authenticated")
    return CurrentUser(username=user.email)


UserDep = Annotated[CurrentUser, Depends(get_current_user)]


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_bill_store(request: Request) -> BillStore:
    store: BillStore = request.app.state.bill_store
    return store


def get_search(request: Request) -> SearchBackend:
    backend: SearchBackend = request.app.state.search
    return backend


SettingsDep = Annotated[Settings, Depends(get_settings)]
BillStoreDep = Annotated[BillStore, Depends(get_bill_store)]
SearchDep = Annotated[SearchBackend, Depends(get_search)]

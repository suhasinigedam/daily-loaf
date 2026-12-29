"""The dashboard: one request for the morning screen. Login required."""

from fastapi import APIRouter

from app.api.deps import SessionDep, UserDep
from app.schemas.dashboard import DashboardOut
from app.services import dashboard as service

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("")
def get_dashboard(session: SessionDep, user: UserDep) -> DashboardOut:
    return service.dashboard(session)

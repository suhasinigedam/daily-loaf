from fastapi import APIRouter

from app.api.deps import UserDep

router = APIRouter(tags=["auth"])


@router.get("/me")
def me(user: UserDep) -> dict[str, str]:
    return {"username": user.username}

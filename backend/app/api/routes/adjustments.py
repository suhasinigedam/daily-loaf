"""Adjustments: corrections to a customer's balance for a month. Login required."""

from fastapi import APIRouter, Response

from app.api.deps import SessionDep, UserDep
from app.clock import format_month
from app.models import Adjustment
from app.schemas.payments import AdjustmentIn, AdjustmentOut
from app.services import payments as service

router = APIRouter(prefix="/adjustments", tags=["adjustments"])


def to_out(adjustment: Adjustment, customer_name: str) -> AdjustmentOut:
    return AdjustmentOut(
        id=adjustment.id,
        customer_id=adjustment.customer_id,
        customer_name=customer_name,
        amount_cents=adjustment.amount_cents,
        applies_to_month=format_month(adjustment.applies_to_month),
        reason=adjustment.reason,
        created_by=adjustment.created_by,
    )


@router.get("")
def list_adjustments(
    session: SessionDep, user: UserDep, customer_id: int | None = None, month: str | None = None
) -> list[AdjustmentOut]:
    rows = service.list_adjustments(session, customer_id, month)
    return [to_out(a, name) for a, name in rows]


@router.post("", status_code=201)
def add_adjustment(body: AdjustmentIn, session: SessionDep, user: UserDep) -> AdjustmentOut:
    adjustment, customer = service.add_adjustment(session, body, user.username)
    return to_out(adjustment, customer.name)


@router.delete("/{adjustment_id}", status_code=204)
def delete_adjustment(adjustment_id: int, session: SessionDep, user: UserDep) -> Response:
    service.delete_adjustment(session, adjustment_id)
    return Response(status_code=204)

"""Payments: list by customer and month, record, delete. Login required."""

from fastapi import APIRouter, Response

from app.api.deps import SessionDep, UserDep
from app.models import Payment
from app.schemas.payments import PaymentIn, PaymentOut
from app.services import payments as service

router = APIRouter(prefix="/payments", tags=["payments"])


def to_out(payment: Payment, customer_name: str) -> PaymentOut:
    return PaymentOut(
        id=payment.id,
        customer_id=payment.customer_id,
        customer_name=customer_name,
        amount_cents=payment.amount_cents,
        paid_on=payment.paid_on,
        method=payment.method,
        note=payment.note,
        created_by=payment.created_by,
    )


@router.get("")
def list_payments(
    session: SessionDep, user: UserDep, customer_id: int | None = None, month: str | None = None
) -> list[PaymentOut]:
    return [to_out(p, name) for p, name in service.list_payments(session, customer_id, month)]


@router.post("", status_code=201)
def record_payment(body: PaymentIn, session: SessionDep, user: UserDep) -> PaymentOut:
    payment, customer = service.record_payment(session, body, user.username)
    return to_out(payment, customer.name)


@router.delete("/{payment_id}", status_code=204)
def delete_payment(payment_id: int, session: SessionDep, user: UserDep) -> Response:
    service.delete_payment(session, payment_id)
    return Response(status_code=204)

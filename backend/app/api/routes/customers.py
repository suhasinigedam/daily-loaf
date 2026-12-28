"""Customers: list and search, create, read, change, deactivate, activate, anonymise."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import SessionDep, UserDep
from app.schemas.common import Page
from app.schemas.customers import CustomerDetail, CustomerIn, CustomerOut, CustomerPatch
from app.services import customers as service
from app.services.statements import current_balance

router = APIRouter(prefix="/customers", tags=["customers"])


@router.get("")
def list_customers(
    session: SessionDep,
    user: UserDep,
    q: str = "",
    include_inactive: bool = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[CustomerOut]:
    rows, total = service.search(session, q, include_inactive, limit, offset)
    return Page(items=[CustomerOut.model_validate(c) for c in rows], total=total)


@router.post("", status_code=201)
def create_customer(body: CustomerIn, session: SessionDep, user: UserDep) -> CustomerOut:
    return CustomerOut.model_validate(service.create(session, body, user.username))


@router.get("/{customer_id}")
def get_customer(customer_id: int, session: SessionDep, user: UserDep) -> CustomerDetail:
    customer = service.get_customer(session, customer_id)
    return CustomerDetail(
        **CustomerOut.model_validate(customer).model_dump(),
        balance_cents=current_balance(session, customer.id),
    )


@router.patch("/{customer_id}")
def update_customer(
    customer_id: int, body: CustomerPatch, session: SessionDep, user: UserDep
) -> CustomerOut:
    return CustomerOut.model_validate(service.update(session, customer_id, body, user.username))


@router.post("/{customer_id}/deactivate")
def deactivate_customer(customer_id: int, session: SessionDep, user: UserDep) -> CustomerOut:
    customer = service.set_active(session, customer_id, False, user.username)
    return CustomerOut.model_validate(customer)


@router.post("/{customer_id}/activate")
def activate_customer(customer_id: int, session: SessionDep, user: UserDep) -> CustomerOut:
    customer = service.set_active(session, customer_id, True, user.username)
    return CustomerOut.model_validate(customer)


@router.post("/{customer_id}/anonymise")
def anonymise_customer(customer_id: int, session: SessionDep, user: UserDep) -> CustomerOut:
    return CustomerOut.model_validate(service.anonymise(session, customer_id, user.username))

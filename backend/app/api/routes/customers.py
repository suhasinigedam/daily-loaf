"""GET /customers (list + search) and POST /customers (create). Login required."""

from fastapi import APIRouter, HTTPException
from sqlalchemy import or_, select

from app.api.deps import SessionDep, UserDep
from app.models import Customer
from app.models.base import touch
from app.schemas.customers import CustomerIn, CustomerOut

router = APIRouter(prefix="/customers", tags=["customers"])


@router.post("/{customer_id}/deactivate")
def deactivate_customer(customer_id: int, session: SessionDep, user: UserDep) -> CustomerOut:
    customer = session.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    customer.is_active = False
    touch(customer, user.username)
    session.flush()
    return CustomerOut.model_validate(customer)


@router.get("")
def list_customers(session: SessionDep, user: UserDep, q: str = "") -> list[CustomerOut]:
    stmt = select(Customer).order_by(Customer.name)
    search = q.strip()
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(or_(Customer.name.ilike(pattern), Customer.phone.ilike(pattern)))
    return [CustomerOut.model_validate(c) for c in session.scalars(stmt)]


@router.post("", status_code=201)
def create_customer(body: CustomerIn, session: SessionDep, user: UserDep) -> CustomerOut:
    customer = Customer(**body.model_dump())
    touch(customer, user.username)
    session.add(customer)
    session.flush()
    return CustomerOut.model_validate(customer)

"""Monthly statements: generate drafts for a month, list, and one with its lines."""

from dataclasses import asdict

from fastapi import APIRouter

from app.api.deps import SessionDep, UserDep
from app.clock import format_month, parse_month
from app.models import Customer, MonthlyStatement
from app.schemas.statements import GenerateIn, StatementDetail, StatementLineOut, StatementOut
from app.services import statements as service

router = APIRouter(prefix="/statements", tags=["statements"])


def to_out(s: MonthlyStatement, c: Customer) -> StatementOut:
    month = format_month(s.month)
    return StatementOut(
        id=s.id,
        customer_id=s.customer_id,
        customer_name=c.name,
        customer_phone=c.phone,
        month=month,
        invoice_number=f"{month}-{s.customer_id}",
        opening_cents=s.opening_cents,
        orders_cents=s.orders_cents,
        payments_cents=s.payments_cents,
        adjustments_cents=s.adjustments_cents,
        closing_cents=s.closing_cents,
        status=s.status,
        issued_at=s.issued_at,
        has_pdf=s.pdf_s3_key is not None,
    )


@router.post("/generate")
def generate(body: GenerateIn, session: SessionDep, user: UserDep) -> list[StatementOut]:
    service.generate_month(session, parse_month(body.month), user.username)
    return [to_out(s, c) for s, c in service.list_statements(session, body.month, None)]


@router.get("")
def list_statements(
    session: SessionDep, user: UserDep, month: str | None = None, customer_id: int | None = None
) -> list[StatementOut]:
    return [to_out(s, c) for s, c in service.list_statements(session, month, customer_id)]


@router.get("/{statement_id}")
def get_statement(statement_id: int, session: SessionDep, user: UserDep) -> StatementDetail:
    s, c = service.get_statement(session, statement_id)
    lines = service.statement_lines(session, s.customer_id, s.month)
    return StatementDetail(
        **to_out(s, c).model_dump(),
        lines=[StatementLineOut(**asdict(line)) for line in lines],
    )

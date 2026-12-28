"""Monthly statements: generate drafts, carry balances forward, and current balances.

closing = opening + delivered orders - payments + adjustments; the closing becomes next
month's opening. Months are generated in order, so nothing is skipped or counted twice.
"""

from collections.abc import Sequence
from datetime import UTC, date, datetime

from sqlalchemy import Row
from sqlalchemy.orm import Session

from app.clock import (
    format_month,
    month_end,
    month_start,
    next_month,
    parse_month,
    prev_month,
    today_berlin,
)
from app.config import Settings
from app.domain.enums import StatementStatus
from app.domain.statements import StatementLine, StatementTotals, compute_statement
from app.errors import DomainError, ErrorCode
from app.models import BillingMonth, Customer, MonthlyStatement
from app.models.base import touch
from app.pdf.render import BillData, render_bill_pdf
from app.repositories import statements as repo
from app.storage import BillStore


def generate_month(session: Session, month: date, username: str) -> list[MonthlyStatement]:
    month = month_start(month)
    if month > month_start(today_berlin()):
        # A future month would count as "later month generated" and lock every month before it.
        raise DomainError(
            ErrorCode.VALIDATION_ERROR, "This month hasn't started yet", field="month"
        )

    generated = repo.generated_months(session)
    if any(m > month for m in generated):
        raise DomainError(
            ErrorCode.LATER_MONTH_GENERATED,
            "A later month has already been generated",
            field="month",
        )
    # Only when an earlier month exists: the very first month starts the ledger.
    if any(m < month for m in generated):
        prev = prev_month(month)
        if prev not in generated or repo.has_draft(session, prev):
            raise DomainError(
                ErrorCode.PREVIOUS_MONTH_NOT_ISSUED,
                "Issue last month's bills first",
                field="month",
            )

    # Regenerating is safe: drafts are rebuilt from scratch, issued bills are never touched.
    repo.delete_drafts(session, month)

    end = next_month(month)
    openings = repo.closings(session, prev_month(month))
    orders = repo.delivered_totals(session, month, end)
    payments = repo.payment_totals(session, month, end)
    adjustments = repo.adjustment_totals(session, month, end)
    issued = repo.issued_customer_ids(session, month)

    customer_ids = (set(openings) | set(orders) | set(payments) | set(adjustments)) - issued
    for cid in sorted(customer_ids):
        totals = compute_statement(
            openings.get(cid, 0),
            [orders.get(cid, 0)],
            [payments.get(cid, 0)],
            [adjustments.get(cid, 0)],
        )
        has_activity = cid in orders or cid in payments or cid in adjustments
        if not has_activity and totals.opening_cents == 0:
            continue  # nothing owed and nothing happened: no bill
        statement = MonthlyStatement(
            customer_id=cid,
            month=month,
            opening_cents=totals.opening_cents,
            orders_cents=totals.orders_cents,
            payments_cents=totals.payments_cents,
            adjustments_cents=totals.adjustments_cents,
            closing_cents=totals.closing_cents,
        )
        touch(statement, username)
        session.add(statement)

    if month not in generated:
        session.add(BillingMonth(month=month, generated_by=username))
    session.flush()
    return [s for s, _ in repo.statements(session, month, None)]


def list_statements(
    session: Session, month: str | None, customer_id: int | None
) -> Sequence[Row[MonthlyStatement, Customer]]:
    return repo.statements(session, parse_month(month) if month else None, customer_id)


def get_statement(session: Session, statement_id: int) -> Row[MonthlyStatement, Customer]:
    row = repo.statement(session, statement_id)
    if row is None:
        raise DomainError(ErrorCode.NOT_FOUND, "Statement not found", field="statement_id")
    return row


def statement_lines(session: Session, customer_id: int, month: date) -> list[StatementLine]:
    """Delivered items in the month, by date, then order, then product display order."""
    return repo.lines(session, customer_id, month, next_month(month))


def balances(session: Session, customer_id: int | None = None) -> dict[int, int]:
    """{customer_id: what they owe now}, counting from the first generated month."""
    start = repo.ledger_start(session)
    orders = repo.delivered_totals(session, start, None, customer_id)
    payments = repo.payment_totals(session, start, None, customer_id)
    adjustments = repo.adjustment_totals(session, start, None, customer_id)
    ids = set(orders) | set(payments) | set(adjustments)
    return {cid: orders.get(cid, 0) - payments.get(cid, 0) + adjustments.get(cid, 0) for cid in ids}


def current_balance(session: Session, customer_id: int) -> int:
    return balances(session, customer_id).get(customer_id, 0)


def outstanding_total(session: Session) -> int:
    """Everything customers owe; credits don't reduce what others owe."""
    return sum(max(b, 0) for b in balances(session).values())


# --- Issuing and PDFs (BE-10) ---


def invoice_number(statement: MonthlyStatement) -> str:
    return f"{format_month(statement.month)}-{statement.customer_id}"


def pdf_key(statement: MonthlyStatement) -> str:
    return f"statements/{format_month(statement.month)}/{statement.customer_id}.pdf"


def _refresh_draft(session: Session, statement: MonthlyStatement) -> StatementTotals:
    """Recalculate a draft from today's data, so the totals match the lines on the PDF.

    An order delivered after the drafts were generated would otherwise appear in the lines
    but not in the totals.
    """
    cid, month = statement.customer_id, statement.month
    end = next_month(month)
    totals = compute_statement(
        repo.closings(session, prev_month(month)).get(cid, 0),
        [repo.delivered_totals(session, month, end, cid).get(cid, 0)],
        [repo.payment_totals(session, month, end, cid).get(cid, 0)],
        [repo.adjustment_totals(session, month, end, cid).get(cid, 0)],
    )
    statement.opening_cents = totals.opening_cents
    statement.orders_cents = totals.orders_cents
    statement.payments_cents = totals.payments_cents
    statement.adjustments_cents = totals.adjustments_cents
    statement.closing_cents = totals.closing_cents
    return totals


def issue_statement(
    session: Session, statement_id: int, username: str, store: BillStore, settings: Settings
) -> MonthlyStatement:
    # FOR UPDATE: two clicks on "Issue" at once can't both issue the same bill.
    statement = session.get(MonthlyStatement, statement_id, with_for_update=True)
    if statement is None:
        raise DomainError(ErrorCode.NOT_FOUND, "Statement not found", field="statement_id")
    if statement.status is not StatementStatus.DRAFT:
        raise DomainError(ErrorCode.STATEMENT_ALREADY_ISSUED, "This bill is already issued")
    today = today_berlin()
    if today <= month_end(statement.month):
        # Otherwise deliveries later this month would be locked out of the bill.
        raise DomainError(
            ErrorCode.MONTH_NOT_ENDED, "Bills can be issued after the month ends", field="month"
        )

    customer = session.get_one(Customer, statement.customer_id)
    totals = _refresh_draft(session, statement)
    pdf = render_bill_pdf(
        BillData(
            business_name=settings.business_name,
            business_address=settings.business_address,
            customer_name=customer.name,
            customer_address=customer.address,
            invoice_number=invoice_number(statement),
            issue_date=today,
            period_start=statement.month,
            period_end=month_end(statement.month),
            lines=statement_lines(session, customer.id, statement.month),
            totals=totals,
        )
    )
    key = pdf_key(statement)
    store.put(key, pdf)

    statement.status = StatementStatus.ISSUED
    statement.issued_at = datetime.now(UTC)
    statement.pdf_s3_key = key
    touch(statement, username)
    session.flush()
    return statement


def issued_pdf_key(session: Session, statement_id: int) -> tuple[MonthlyStatement, str]:
    statement = session.get(MonthlyStatement, statement_id)
    if statement is None:
        raise DomainError(ErrorCode.NOT_FOUND, "Statement not found", field="statement_id")
    if statement.status is not StatementStatus.ISSUED or statement.pdf_s3_key is None:
        raise DomainError(ErrorCode.STATEMENT_NOT_ISSUED, "Issue this bill before downloading it")
    return statement, statement.pdf_s3_key

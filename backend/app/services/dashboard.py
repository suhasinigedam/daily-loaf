"""The dashboard: what to bake today, today's orders by status, and what is owed."""

from sqlalchemy.orm import Session

from app.clock import today_berlin
from app.domain.enums import OrderStatus
from app.repositories import dashboard as repo
from app.schemas.dashboard import BakingTotal, DashboardOut
from app.services.statements import outstanding_total

# Orders that still have to be baked. Delivered ones are done; cancelled ones never will be.
TO_BAKE = (OrderStatus.PENDING, OrderStatus.CONFIRMED, OrderStatus.IN_PREP)


def dashboard(session: Session) -> DashboardOut:
    # "Today" is today in Berlin: at 00:30 Berlin it is already tomorrow, while UTC is not.
    today = today_berlin()
    counts = repo.status_counts(session, today)
    return DashboardOut(
        date=today,
        # Every status is present, so the screen can show "0" without guessing.
        orders_by_status={s: counts.get(s, 0) for s in OrderStatus},
        baking_totals=[
            BakingTotal(product_code=code, product_name=name, quantity=qty)
            for code, name, qty in repo.quantities(session, today, TO_BAKE)
        ],
        outstanding_cents=outstanding_total(session),
    )

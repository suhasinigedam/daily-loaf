from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session


def test_products_and_initial_rates_seeded(session: Session) -> None:
    rows = session.execute(
        text(
            "select p.code, p.name, r.price_cents, r.effective_from from products p "
            "join product_rates r on r.product_id = p.id order by p.sort_order"
        )
    ).all()
    assert [(c, n, pr) for c, n, pr, _ in rows] == [
        ("MINI_PAV", "Mini pav", 40),
        ("MEDIUM_PAV", "Medium pav", 55),
        ("NORMAL_PAV", "Normal pav", 60),
        ("BROWNIE", "Brownie", 100),
        ("ROTI", "Roti", 100),
    ]
    assert {d for *_, d in rows} == {date(2026, 1, 1)}

"""seed products and initial rates

Revision ID: 06fb3bb28d4a
Revises: 1c50aa28ec22
Create Date: 2026-12-28 13:17:10.276877

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "06fb3bb28d4a"
down_revision: str | Sequence[str] | None = "1c50aa28ec22"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# The five products the bakery sells, with the prices that start on 1 January 2026.
# Prices are in cents. This is reference data: every environment gets exactly these rows.
PRODUCTS = [
    ("MINI_PAV", "Mini pav", 1, 40),
    ("MEDIUM_PAV", "Medium pav", 2, 55),
    ("NORMAL_PAV", "Normal pav", 3, 60),
    ("BROWNIE", "Brownie", 4, 100),
    ("ROTI", "Roti", 5, 100),
]
FIRST_DAY = "2026-01-01"
CODES = [code for code, *_ in PRODUCTS]


def upgrade() -> None:
    """Insert the products, then one starting rate for each."""
    conn = op.get_bind()
    for code, name, sort_order, price_cents in PRODUCTS:
        # RETURNING id gives back the new product's id, so the rate can point at it.
        product_id = conn.execute(
            sa.text(
                "insert into products (code, name, sort_order, created_by, updated_by) "
                "values (:code, :name, :sort_order, 'system', 'system') returning id"
            ),
            {"code": code, "name": name, "sort_order": sort_order},
        ).scalar_one()
        conn.execute(
            sa.text(
                "insert into product_rates "
                "(product_id, price_cents, effective_from, created_by, updated_by) "
                "values (:product_id, :price_cents, :effective_from, 'system', 'system')"
            ),
            {"product_id": product_id, "price_cents": price_cents, "effective_from": FIRST_DAY},
        )


def downgrade() -> None:
    """Remove exactly what upgrade() added: rates first, because they point at products."""
    conn = op.get_bind()
    codes = sa.bindparam("codes", expanding=True)
    conn.execute(
        sa.text(
            "delete from product_rates where product_id in "
            "(select id from products where code in :codes)"
        ).bindparams(codes),
        {"codes": CODES},
    )
    conn.execute(
        sa.text("delete from products where code in :codes").bindparams(codes),
        {"codes": CODES},
    )

"""Products and their prices. A price is never overwritten: a new rate starts on a new date."""

from datetime import date

from sqlalchemy import CheckConstraint, ForeignKey, Identity, String, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import AuditMixin, Base


class Product(AuditMixin, Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
    sort_order: Mapped[int]

    rates: Mapped[list["ProductRate"]] = relationship(back_populates="product")


class ProductRate(AuditMixin, Base):
    __tablename__ = "product_rates"
    __table_args__ = (
        UniqueConstraint("product_id", "effective_from"),
        CheckConstraint("price_cents > 0", name="price_positive"),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    price_cents: Mapped[int]
    effective_from: Mapped[date]

    product: Mapped[Product] = relationship(back_populates="rates")

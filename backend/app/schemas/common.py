"""Shapes shared by several resources."""

from pydantic import BaseModel


class Page[T](BaseModel):
    """One page of a list, plus how many rows match in total (for "showing 1–50 of 120")."""

    items: list[T]
    total: int

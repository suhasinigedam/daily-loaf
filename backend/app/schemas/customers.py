"""The JSON shapes for customers: what the API accepts and what it returns."""

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CustomerIn(BaseModel):
    """Sent by the frontend to create a customer."""

    name: str = Field(max_length=200)
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = None
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name is required")
        return value


class CustomerOut(BaseModel):
    """Returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    phone: str | None
    address: str | None
    notes: str | None
    is_active: bool

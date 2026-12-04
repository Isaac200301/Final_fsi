"""DTOs de clientes y ventas."""
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from backend.app.schemas.catalog import BranchRead, ORMModel

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class CustomerCreate(BaseModel):
    document: str = Field(pattern=r"^\d{6,12}$", description="Documento numérico de 6 a 12 dígitos")
    full_name: str = Field(min_length=3, max_length=120)
    email: str = Field(pattern=EMAIL_PATTERN, max_length=120)
    phone: str = Field(min_length=7, max_length=30)


class CustomerUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=3, max_length=120)
    email: str | None = Field(default=None, pattern=EMAIL_PATTERN, max_length=120)
    phone: str | None = Field(default=None, min_length=7, max_length=30)


class CustomerRead(ORMModel):
    id: int
    document: str
    full_name: str
    email: str
    phone: str


class SaleItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=1000)


class SaleCreate(BaseModel):
    branch_id: int = Field(gt=0)
    customer_id: int | None = Field(default=None, gt=0)
    items: list[SaleItemCreate] = Field(min_length=1, max_length=100)

    @field_validator("items")
    @classmethod
    def products_must_be_unique(cls, items: list[SaleItemCreate]) -> list[SaleItemCreate]:
        ids = [item.product_id for item in items]
        if len(ids) != len(set(ids)):
            raise ValueError("Cada producto debe aparecer una sola vez en la venta")
        return items


class SaleItemRead(ORMModel):
    product_id: int
    product_name: str
    quantity: int
    unit_price: float
    subtotal: float


class SaleRead(ORMModel):
    id: int
    created_at: datetime
    branch: BranchRead
    customer: CustomerRead | None
    total: float
    total_cost: float
    items: list[SaleItemRead]

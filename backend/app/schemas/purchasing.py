"""DTOs de órdenes de compra."""
from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from backend.app.schemas.catalog import BranchRead, ORMModel, SupplierRead


class PurchaseOrderItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=100000)


class PurchaseOrderCreate(BaseModel):
    supplier_id: int = Field(gt=0)
    branch_id: int = Field(gt=0)
    expected_date: date | None = Field(default=None, description="Si se omite, se calcula con el tiempo de entrega del proveedor")
    notes: str = Field(default="", max_length=500)
    items: list[PurchaseOrderItemCreate] = Field(min_length=1, max_length=100)

    @field_validator("items")
    @classmethod
    def products_must_be_unique(cls, items: list[PurchaseOrderItemCreate]) -> list[PurchaseOrderItemCreate]:
        ids = [item.product_id for item in items]
        if len(ids) != len(set(ids)):
            raise ValueError("Cada producto debe aparecer una sola vez en la orden")
        return items


class PurchaseOrderItemRead(ORMModel):
    product_id: int
    product_name: str
    quantity: int
    unit_cost: float


class PurchaseOrderRead(ORMModel):
    id: int
    status: str
    created_at: datetime
    expected_date: date
    received_date: date | None
    created_by: str
    notes: str
    supplier: SupplierRead
    branch: BranchRead
    total: float
    delivered_on_time: bool | None
    items: list[PurchaseOrderItemRead]

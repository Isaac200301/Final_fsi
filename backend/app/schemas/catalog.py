"""DTOs de catálogo con validaciones de entrada."""
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class BranchRead(ORMModel):
    id: int
    name: str
    city: str
    address: str
    active: bool


class CategoryRead(ORMModel):
    id: int
    name: str


class SupplierBase(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    nit: str = Field(pattern=r"^\d{6,12}-\d$", description="NIT con dígito de verificación, p. ej. 900123456-7")
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)
    phone: str = Field(min_length=7, max_length=30)
    lead_time_days: int = Field(ge=1, le=60)


class SupplierCreate(SupplierBase):
    pass


class SupplierUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    email: str | None = Field(default=None, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)
    phone: str | None = Field(default=None, min_length=7, max_length=30)
    lead_time_days: int | None = Field(default=None, ge=1, le=60)
    active: bool | None = None


class SupplierRead(ORMModel):
    id: int
    name: str
    nit: str
    email: str
    phone: str
    lead_time_days: int
    active: bool


class ProductBase(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    category_id: int = Field(gt=0)
    supplier_id: int = Field(gt=0)
    unit_cost: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    unit_price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    min_stock: int = Field(ge=0, le=100000)


class ProductCreate(ProductBase):
    sku: str = Field(pattern=r"^[A-Z]{3}-\d{3,6}$", description="Formato AAA-000, p. ej. LAC-001")

    @model_validator(mode="after")
    def price_must_cover_cost(self) -> "ProductCreate":
        if self.unit_price <= self.unit_cost:
            raise ValueError("El precio de venta debe ser mayor que el costo unitario")
        return self


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    category_id: int | None = Field(default=None, gt=0)
    supplier_id: int | None = Field(default=None, gt=0)
    unit_cost: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    unit_price: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    min_stock: int | None = Field(default=None, ge=0, le=100000)
    active: bool | None = None


class ProductRead(ORMModel):
    id: int
    sku: str
    name: str
    category_id: int
    supplier_id: int
    unit_cost: float
    unit_price: float
    min_stock: int
    active: bool
    category: CategoryRead
    supplier: SupplierRead


class InventoryRead(ORMModel):
    id: int
    branch_id: int
    product_id: int
    quantity: int
    branch: BranchRead
    product: ProductRead


class InventoryAdjust(BaseModel):
    branch_id: int = Field(gt=0)
    product_id: int = Field(gt=0)
    quantity: int = Field(ge=0, le=1_000_000, description="Nueva cantidad absoluta tras conteo físico")
    reason: str = Field(min_length=3, max_length=200)

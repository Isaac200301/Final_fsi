"""Órdenes de compra a proveedores (flujo de abastecimiento)."""
import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base
from backend.app.models.catalog import Branch, Product, Supplier


class PurchaseOrderStatus(str, enum.Enum):
    """Estados del ciclo de vida de una orden de compra.

    BORRADOR: propuesta (p. ej. generada por el agente de inventario); requiere aprobación humana.
    PENDIENTE: aprobada y enviada al proveedor, a la espera de entrega.
    RECIBIDA: mercancía recibida; las existencias de la sucursal se actualizan.
    CANCELADA: anulada.
    """

    DRAFT = "BORRADOR"
    PENDING = "PENDIENTE"
    RECEIVED = "RECIBIDA"
    CANCELLED = "CANCELADA"


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"))
    status: Mapped[PurchaseOrderStatus] = mapped_column(
        Enum(PurchaseOrderStatus, values_callable=lambda e: [m.value for m in e]),
        default=PurchaseOrderStatus.DRAFT,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime)
    expected_date: Mapped[date] = mapped_column(Date)
    received_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_by: Mapped[str] = mapped_column(String(60), default="usuario")
    notes: Mapped[str] = mapped_column(String(500), default="")

    supplier: Mapped[Supplier] = relationship(lazy="joined")
    branch: Mapped[Branch] = relationship(lazy="joined")
    items: Mapped[list["PurchaseOrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", lazy="selectin"
    )

    @property
    def total(self) -> Decimal:
        return sum((item.quantity * item.unit_cost for item in self.items), Decimal("0"))

    @property
    def delivered_on_time(self) -> bool | None:
        if self.received_date is None:
            return None
        return self.received_date <= self.expected_date


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("purchase_orders.id", ondelete="CASCADE"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    order: Mapped[PurchaseOrder] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(lazy="joined")

    @property
    def product_name(self) -> str:
        return self.product.name

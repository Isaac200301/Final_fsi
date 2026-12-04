"""Flujo de abastecimiento: creación, aprobación, recepción y cancelación de órdenes de compra.

Transiciones válidas:  BORRADOR -> PENDIENTE -> RECIBIDA
                       BORRADOR | PENDIENTE -> CANCELADA
"""
from collections.abc import Sequence
from datetime import timedelta

from sqlalchemy.orm import Session

from backend.app.core.clock import Clock, SystemClock
from backend.app.core.exceptions import BusinessRuleError, InvalidStateTransitionError
from backend.app.models import Inventory, PurchaseOrder, PurchaseOrderItem, PurchaseOrderStatus as Status
from backend.app.repositories.catalog import (
    BranchRepository, InventoryRepository, ProductRepository, SupplierRepository,
)
from backend.app.repositories.purchasing import PurchaseOrderRepository
from backend.app.schemas.purchasing import PurchaseOrderCreate
from backend.app.services.audit import AuditService

ALLOWED_TRANSITIONS: dict[Status, set[Status]] = {
    Status.DRAFT: {Status.PENDING, Status.CANCELLED},
    Status.PENDING: {Status.RECEIVED, Status.CANCELLED},
    Status.RECEIVED: set(),
    Status.CANCELLED: set(),
}


class PurchasingService:
    def __init__(self, session: Session, audit: AuditService, clock: Clock | None = None):
        self._session = session
        self._audit = audit
        self._clock = clock or SystemClock()
        self._orders = PurchaseOrderRepository(session)
        self._suppliers = SupplierRepository(session)
        self._branches = BranchRepository(session)
        self._products = ProductRepository(session)
        self._inventory = InventoryRepository(session)

    def list(self, status: Status | None = None, supplier_id: int | None = None,
             branch_id: int | None = None) -> Sequence[PurchaseOrder]:
        return self._orders.list_filtered(status, supplier_id, branch_id)

    def get(self, order_id: int) -> PurchaseOrder:
        return self._orders.get_or_raise(order_id)

    def create(self, data: PurchaseOrderCreate, created_by: str = "usuario") -> PurchaseOrder:
        supplier = self._suppliers.get_or_raise(data.supplier_id)
        if not supplier.active:
            raise BusinessRuleError(f"El proveedor {supplier.name} está inactivo")
        self._branches.get_or_raise(data.branch_id)
        today = self._clock.today()
        expected = data.expected_date or today + timedelta(days=supplier.lead_time_days)
        if expected < today:
            raise BusinessRuleError("La fecha esperada de entrega no puede estar en el pasado")

        order = PurchaseOrder(supplier_id=supplier.id, branch_id=data.branch_id, status=Status.DRAFT,
                              created_at=self._clock.now(), expected_date=expected,
                              created_by=created_by, notes=data.notes)
        for line in data.items:
            product = self._products.get_or_raise(line.product_id)
            if product.supplier_id != supplier.id:
                raise BusinessRuleError(f"El producto {product.name} no es suministrado por {supplier.name}")
            order.items.append(PurchaseOrderItem(product_id=product.id, quantity=line.quantity,
                                                 unit_cost=product.unit_cost))
        self._orders.add(order)
        self._audit.record("CREAR", "orden_compra", order.id,
                           {"proveedor": supplier.name, "lineas": len(order.items)}, actor=created_by)
        self._session.commit()
        return order

    def approve(self, order_id: int, actor: str = "usuario") -> PurchaseOrder:
        """Aprobación humana: la orden pasa a PENDIENTE (enviada al proveedor)."""
        order = self._transition(order_id, Status.PENDING)
        self._audit.record("APROBAR", "orden_compra", order.id, "Orden aprobada y enviada", actor=actor)
        self._session.commit()
        return order

    def receive(self, order_id: int, actor: str = "usuario") -> PurchaseOrder:
        """Recepción de mercancía: incrementa las existencias de la sucursal destino."""
        order = self._transition(order_id, Status.RECEIVED)
        order.received_date = self._clock.today()
        for item in order.items:
            stock = self._inventory.get_for(order.branch_id, item.product_id)
            if stock is None:
                stock = self._inventory.add(Inventory(branch_id=order.branch_id, product_id=item.product_id, quantity=0))
            stock.quantity += item.quantity
        self._audit.record("RECIBIR", "orden_compra", order.id,
                           {"a_tiempo": order.delivered_on_time, "lineas": len(order.items)}, actor=actor)
        self._session.commit()
        return order

    def cancel(self, order_id: int, actor: str = "usuario") -> PurchaseOrder:
        order = self._transition(order_id, Status.CANCELLED)
        self._audit.record("CANCELAR", "orden_compra", order.id, "Orden cancelada", actor=actor)
        self._session.commit()
        return order

    def _transition(self, order_id: int, target: Status) -> PurchaseOrder:
        order = self._orders.get_or_raise(order_id)
        if target not in ALLOWED_TRANSITIONS[order.status]:
            raise InvalidStateTransitionError(
                f"No se puede pasar la orden {order.id} de {order.status.value} a {target.value}"
            )
        order.status = target
        return order

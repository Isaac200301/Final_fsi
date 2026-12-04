"""Repositorio de órdenes de compra."""
from collections.abc import Sequence

from sqlalchemy import select

from backend.app.models import PurchaseOrder, PurchaseOrderStatus
from backend.app.repositories.base import SqlAlchemyRepository


class PurchaseOrderRepository(SqlAlchemyRepository[PurchaseOrder]):
    model = PurchaseOrder
    entity_label = "Orden de compra"

    def list_filtered(
        self, status: PurchaseOrderStatus | None, supplier_id: int | None, branch_id: int | None
    ) -> Sequence[PurchaseOrder]:
        stmt = select(PurchaseOrder).order_by(PurchaseOrder.created_at.desc())
        if status:
            stmt = stmt.where(PurchaseOrder.status == status)
        if supplier_id:
            stmt = stmt.where(PurchaseOrder.supplier_id == supplier_id)
        if branch_id:
            stmt = stmt.where(PurchaseOrder.branch_id == branch_id)
        return self.session.scalars(stmt).unique().all()

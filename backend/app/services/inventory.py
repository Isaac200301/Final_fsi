"""Consulta y ajuste de existencias por sucursal."""
from collections.abc import Sequence

from sqlalchemy.orm import Session

from backend.app.core.exceptions import NotFoundError
from backend.app.models import Inventory
from backend.app.repositories.catalog import BranchRepository, InventoryRepository, ProductRepository
from backend.app.schemas.catalog import InventoryAdjust
from backend.app.services.audit import AuditService


class InventoryService:
    def __init__(self, session: Session, audit: AuditService):
        self._session = session
        self._audit = audit
        self._inventory = InventoryRepository(session)
        self._branches = BranchRepository(session)
        self._products = ProductRepository(session)

    def list(self, branch_id: int | None = None) -> Sequence[Inventory]:
        if branch_id:
            self._branches.get_or_raise(branch_id)
        return self._inventory.list_filtered(branch_id)

    def adjust(self, data: InventoryAdjust) -> Inventory:
        """Ajuste por conteo físico: fija la cantidad absoluta y deja traza del motivo."""
        self._branches.get_or_raise(data.branch_id)
        self._products.get_or_raise(data.product_id)
        record = self._inventory.get_for(data.branch_id, data.product_id)
        if record is None:
            raise NotFoundError("El producto no está registrado en el inventario de la sucursal")
        previous = record.quantity
        record.quantity = data.quantity
        self._audit.record("AJUSTAR", "inventario", record.id, {
            "sucursal": data.branch_id, "producto": data.product_id,
            "anterior": previous, "nueva": data.quantity, "motivo": data.reason,
        })
        self._session.commit()
        return record

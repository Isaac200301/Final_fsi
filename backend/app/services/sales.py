"""Flujo de negocio de ventas: valida existencias, descuenta inventario y registra la venta."""
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from backend.app.core.clock import Clock, SystemClock
from backend.app.core.exceptions import BusinessRuleError, InsufficientStockError
from backend.app.models import Sale, SaleItem
from backend.app.repositories.catalog import BranchRepository, InventoryRepository, ProductRepository
from backend.app.repositories.sales import CustomerRepository, SaleRepository
from backend.app.schemas.sales import SaleCreate
from backend.app.services.audit import AuditService


class SalesService:
    def __init__(self, session: Session, audit: AuditService, clock: Clock | None = None):
        self._session = session
        self._audit = audit
        self._clock = clock or SystemClock()
        self._sales = SaleRepository(session)
        self._branches = BranchRepository(session)
        self._customers = CustomerRepository(session)
        self._products = ProductRepository(session)
        self._inventory = InventoryRepository(session)

    def list(self, branch_id: int | None = None, start: datetime | None = None,
             end: datetime | None = None, limit: int = 100) -> Sequence[Sale]:
        return self._sales.list_recent(branch_id, start, end, limit)

    def get(self, sale_id: int) -> Sale:
        return self._sales.get_or_raise(sale_id)

    def register(self, data: SaleCreate) -> Sale:
        """Registra una venta de forma atómica: o se aplican todas las líneas o ninguna."""
        branch = self._branches.get_or_raise(data.branch_id)
        if not branch.active:
            raise BusinessRuleError(f"La sucursal {branch.name} está inactiva")
        if data.customer_id is not None:
            self._customers.get_or_raise(data.customer_id)

        sale = Sale(branch_id=branch.id, customer_id=data.customer_id, created_at=self._clock.now(),
                    total=Decimal("0"), total_cost=Decimal("0"))
        try:
            for line in data.items:
                product = self._products.get_or_raise(line.product_id)
                if not product.active:
                    raise BusinessRuleError(f"El producto {product.name} está inactivo")
                stock = self._inventory.get_for(branch.id, product.id)
                available = stock.quantity if stock else 0
                if available < line.quantity:
                    raise InsufficientStockError(
                        f"Existencias insuficientes de {product.name} en {branch.name}: "
                        f"disponibles {available}, solicitadas {line.quantity}"
                    )
                stock.quantity -= line.quantity
                sale.items.append(SaleItem(product_id=product.id, quantity=line.quantity,
                                           unit_price=product.unit_price, unit_cost=product.unit_cost))
                sale.total += product.unit_price * line.quantity
                sale.total_cost += product.unit_cost * line.quantity
            self._sales.add(sale)
            self._audit.record("REGISTRAR", "venta", sale.id, {
                "sucursal": branch.name, "total": sale.total, "lineas": len(sale.items),
            })
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        return sale

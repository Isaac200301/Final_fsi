"""Repositorios de clientes y ventas."""
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import exists, select

from backend.app.models import Customer, Sale, SaleItem
from backend.app.repositories.base import SqlAlchemyRepository


class CustomerRepository(SqlAlchemyRepository[Customer]):
    model = Customer
    entity_label = "Cliente"

    def get_by_document(self, document: str) -> Customer | None:
        return self.session.scalar(select(Customer).where(Customer.document == document))

    def has_sales(self, customer_id: int) -> bool:
        return bool(self.session.scalar(select(exists().where(Sale.customer_id == customer_id))))


class SaleRepository(SqlAlchemyRepository[Sale]):
    model = Sale
    entity_label = "Venta"

    def list_recent(self, branch_id: int | None, start: datetime | None, end: datetime | None, limit: int) -> Sequence[Sale]:
        stmt = select(Sale).order_by(Sale.created_at.desc()).limit(limit)
        if branch_id:
            stmt = stmt.where(Sale.branch_id == branch_id)
        if start:
            stmt = stmt.where(Sale.created_at >= start)
        if end:
            stmt = stmt.where(Sale.created_at < end)
        return self.session.scalars(stmt).unique().all()

    def product_was_sold(self, product_id: int) -> bool:
        return bool(self.session.scalar(select(exists().where(SaleItem.product_id == product_id))))

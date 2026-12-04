"""Repositorios del catálogo e inventario."""
from collections.abc import Sequence

from sqlalchemy import func, or_, select

from backend.app.models import Branch, Category, Inventory, Product, Supplier
from backend.app.repositories.base import SqlAlchemyRepository


class BranchRepository(SqlAlchemyRepository[Branch]):
    model = Branch
    entity_label = "Sucursal"


class CategoryRepository(SqlAlchemyRepository[Category]):
    model = Category
    entity_label = "Categoría"


class SupplierRepository(SqlAlchemyRepository[Supplier]):
    model = Supplier
    entity_label = "Proveedor"

    def get_by_nit(self, nit: str) -> Supplier | None:
        return self.session.scalar(select(Supplier).where(Supplier.nit == nit))


class ProductRepository(SqlAlchemyRepository[Product]):
    model = Product
    entity_label = "Producto"

    def get_by_sku(self, sku: str) -> Product | None:
        return self.session.scalar(select(Product).where(Product.sku == sku))

    def search(self, text: str | None, category_id: int | None, only_active: bool) -> Sequence[Product]:
        stmt = select(Product).order_by(Product.name)
        if text:
            pattern = f"%{text.strip()}%"
            stmt = stmt.where(or_(Product.name.ilike(pattern), Product.sku.ilike(pattern)))
        if category_id:
            stmt = stmt.where(Product.category_id == category_id)
        if only_active:
            stmt = stmt.where(Product.active.is_(True))
        return self.session.scalars(stmt).unique().all()

    def find_by_name(self, text: str) -> Sequence[Product]:
        return self.search(text, None, only_active=False)


class InventoryRepository(SqlAlchemyRepository[Inventory]):
    model = Inventory
    entity_label = "Registro de inventario"

    def get_for(self, branch_id: int, product_id: int) -> Inventory | None:
        stmt = select(Inventory).where(Inventory.branch_id == branch_id, Inventory.product_id == product_id)
        return self.session.scalar(stmt)

    def list_filtered(self, branch_id: int | None, only_active_products: bool = True) -> Sequence[Inventory]:
        stmt = select(Inventory).join(Inventory.product).order_by(Inventory.branch_id, Product.name)
        if branch_id:
            stmt = stmt.where(Inventory.branch_id == branch_id)
        if only_active_products:
            stmt = stmt.where(Product.active.is_(True))
        return self.session.scalars(stmt).unique().all()

    def stock_by_product(self, branch_id: int | None) -> dict[int, int]:
        stmt = select(Inventory.product_id, func.sum(Inventory.quantity)).group_by(Inventory.product_id)
        if branch_id:
            stmt = stmt.where(Inventory.branch_id == branch_id)
        return {product_id: int(qty or 0) for product_id, qty in self.session.execute(stmt)}

    def product_has_stock(self, product_id: int) -> bool:
        stmt = select(func.coalesce(func.sum(Inventory.quantity), 0)).where(Inventory.product_id == product_id)
        return (self.session.scalar(stmt) or 0) > 0

"""Gestión del catálogo (CRUD de productos, proveedores y clientes) con reglas de integridad."""
from collections.abc import Sequence

from sqlalchemy.orm import Session

from backend.app.core.exceptions import BusinessRuleError, ConflictError
from backend.app.models import Branch, Category, Customer, Inventory, Product, Supplier
from backend.app.repositories.catalog import (
    BranchRepository, CategoryRepository, InventoryRepository, ProductRepository, SupplierRepository,
)
from backend.app.repositories.sales import CustomerRepository, SaleRepository
from backend.app.schemas.catalog import ProductCreate, ProductUpdate, SupplierCreate, SupplierUpdate
from backend.app.schemas.sales import CustomerCreate, CustomerUpdate
from backend.app.services.audit import AuditService


class ProductService:
    def __init__(self, session: Session, audit: AuditService):
        self._session = session
        self._audit = audit
        self._products = ProductRepository(session)
        self._categories = CategoryRepository(session)
        self._suppliers = SupplierRepository(session)
        self._branches = BranchRepository(session)
        self._inventory = InventoryRepository(session)
        self._sales = SaleRepository(session)

    def search(self, text: str | None = None, category_id: int | None = None, only_active: bool = False) -> Sequence[Product]:
        return self._products.search(text, category_id, only_active)

    def get(self, product_id: int) -> Product:
        return self._products.get_or_raise(product_id)

    def create(self, data: ProductCreate) -> Product:
        if self._products.get_by_sku(data.sku):
            raise ConflictError(f"Ya existe un producto con SKU {data.sku}")
        self._categories.get_or_raise(data.category_id)
        self._suppliers.get_or_raise(data.supplier_id)
        product = self._products.add(Product(**data.model_dump()))
        # Todo producto nuevo queda registrado en el inventario de cada sucursal con cero unidades.
        for branch in self._branches.list():
            self._inventory.add(Inventory(branch_id=branch.id, product_id=product.id, quantity=0))
        self._audit.record("CREAR", "producto", product.id, {"sku": product.sku, "nombre": product.name})
        self._session.commit()
        return product

    def update(self, product_id: int, data: ProductUpdate) -> Product:
        product = self._products.get_or_raise(product_id)
        changes = data.model_dump(exclude_unset=True)
        if "category_id" in changes:
            self._categories.get_or_raise(changes["category_id"])
        if "supplier_id" in changes:
            self._suppliers.get_or_raise(changes["supplier_id"])
        new_cost = changes.get("unit_cost", product.unit_cost)
        new_price = changes.get("unit_price", product.unit_price)
        if new_price <= new_cost:
            raise BusinessRuleError("El precio de venta debe ser mayor que el costo unitario")
        for field, value in changes.items():
            setattr(product, field, value)
        self._audit.record("ACTUALIZAR", "producto", product.id, changes)
        self._session.commit()
        return product

    def delete(self, product_id: int) -> None:
        """Elimina un producto sin historial; si tiene ventas o existencias, solo se permite desactivarlo."""
        product = self._products.get_or_raise(product_id)
        if self._sales.product_was_sold(product_id):
            raise BusinessRuleError("El producto tiene ventas registradas: desactívelo en lugar de eliminarlo")
        if self._inventory.product_has_stock(product_id):
            raise BusinessRuleError("El producto tiene existencias en inventario: no puede eliminarse")
        self._audit.record("ELIMINAR", "producto", product.id, {"sku": product.sku})
        self._products.delete(product)
        self._session.commit()

    def categories(self) -> Sequence[Category]:
        return self._categories.list()

    def branches(self) -> Sequence[Branch]:
        return self._branches.list()


class SupplierService:
    def __init__(self, session: Session, audit: AuditService):
        self._session = session
        self._audit = audit
        self._suppliers = SupplierRepository(session)

    def list(self) -> Sequence[Supplier]:
        return self._suppliers.list()

    def get(self, supplier_id: int) -> Supplier:
        return self._suppliers.get_or_raise(supplier_id)

    def create(self, data: SupplierCreate) -> Supplier:
        if self._suppliers.get_by_nit(data.nit):
            raise ConflictError(f"Ya existe un proveedor con NIT {data.nit}")
        supplier = self._suppliers.add(Supplier(**data.model_dump()))
        self._audit.record("CREAR", "proveedor", supplier.id, {"nit": supplier.nit, "nombre": supplier.name})
        self._session.commit()
        return supplier

    def update(self, supplier_id: int, data: SupplierUpdate) -> Supplier:
        supplier = self._suppliers.get_or_raise(supplier_id)
        changes = data.model_dump(exclude_unset=True)
        for field, value in changes.items():
            setattr(supplier, field, value)
        self._audit.record("ACTUALIZAR", "proveedor", supplier.id, changes)
        self._session.commit()
        return supplier


class CustomerService:
    def __init__(self, session: Session, audit: AuditService):
        self._session = session
        self._audit = audit
        self._customers = CustomerRepository(session)

    def list(self) -> Sequence[Customer]:
        return self._customers.list()

    def get(self, customer_id: int) -> Customer:
        return self._customers.get_or_raise(customer_id)

    def create(self, data: CustomerCreate) -> Customer:
        if self._customers.get_by_document(data.document):
            raise ConflictError(f"Ya existe un cliente con documento {data.document}")
        customer = self._customers.add(Customer(**data.model_dump()))
        self._audit.record("CREAR", "cliente", customer.id, {"documento": customer.document})
        self._session.commit()
        return customer

    def update(self, customer_id: int, data: CustomerUpdate) -> Customer:
        customer = self._customers.get_or_raise(customer_id)
        changes = data.model_dump(exclude_unset=True)
        for field, value in changes.items():
            setattr(customer, field, value)
        self._audit.record("ACTUALIZAR", "cliente", customer.id, changes)
        self._session.commit()
        return customer

    def delete(self, customer_id: int) -> None:
        customer = self._customers.get_or_raise(customer_id)
        if self._customers.has_sales(customer_id):
            raise BusinessRuleError("El cliente tiene compras registradas y no puede eliminarse")
        self._audit.record("ELIMINAR", "cliente", customer.id, {"documento": customer.document})
        self._customers.delete(customer)
        self._session.commit()

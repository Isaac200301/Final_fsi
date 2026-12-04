"""Pruebas de los flujos de negocio: ventas y órdenes de compra, con sus validaciones."""
import pytest

from backend.app.core.exceptions import (
    BusinessRuleError, ConflictError, InsufficientStockError, InvalidStateTransitionError, NotFoundError,
)
from backend.app.models import AuditLog, PurchaseOrderStatus
from backend.app.repositories.catalog import InventoryRepository
from backend.app.schemas.catalog import ProductCreate, ProductUpdate
from backend.app.schemas.purchasing import PurchaseOrderCreate
from backend.app.schemas.sales import SaleCreate
from backend.app.services.catalog import ProductService
from backend.app.services.purchasing import PurchasingService
from backend.app.services.sales import SalesService


def stock(db, branch_id, product_id):
    return InventoryRepository(db).get_for(branch_id, product_id).quantity


# ------------------------------------------------------------------ ventas
def test_sale_decrements_inventory_and_records_totals(db, audit, clock):
    sale = SalesService(db, audit, clock).register(SaleCreate(branch_id=1, customer_id=1, items=[{"product_id": 1, "quantity": 3}]))
    assert float(sale.total) == 12000 and float(sale.total_cost) == 9000
    assert stock(db, 1, 1) == 17
    assert db.query(AuditLog).filter_by(entity="venta", entity_id=sale.id).count() == 1


def test_sale_with_insufficient_stock_is_rejected(db, audit, clock):
    with pytest.raises(InsufficientStockError, match="disponibles 0"):
        SalesService(db, audit, clock).register(SaleCreate(branch_id=1, items=[{"product_id": 2, "quantity": 1}]))


def test_sale_is_atomic_when_a_line_fails(db, audit, clock):
    with pytest.raises(InsufficientStockError):
        SalesService(db, audit, clock).register(SaleCreate(branch_id=1, items=[
            {"product_id": 1, "quantity": 5}, {"product_id": 2, "quantity": 1}]))
    assert stock(db, 1, 1) == 20  # la primera línea no se aplicó


def test_sale_rejects_unknown_customer(db, audit, clock):
    with pytest.raises(NotFoundError):
        SalesService(db, audit, clock).register(SaleCreate(branch_id=1, customer_id=999, items=[{"product_id": 1, "quantity": 1}]))


def test_sale_schema_rejects_duplicated_products():
    with pytest.raises(ValueError, match="una sola vez"):
        SaleCreate(branch_id=1, items=[{"product_id": 1, "quantity": 1}, {"product_id": 1, "quantity": 2}])


# ------------------------------------------------------------------ compras
def test_purchase_order_full_lifecycle_updates_inventory(db, audit, clock):
    service = PurchasingService(db, audit, clock)
    order = service.create(PurchaseOrderCreate(supplier_id=1, branch_id=1, items=[{"product_id": 2, "quantity": 40}]))
    assert order.status == PurchaseOrderStatus.DRAFT
    assert order.expected_date == clock.today().replace(day=6)  # tiempo de entrega de 2 días
    service.approve(order.id)
    received = service.receive(order.id)
    assert received.status == PurchaseOrderStatus.RECEIVED and received.delivered_on_time is True
    assert stock(db, 1, 2) == 40


def test_cannot_receive_a_draft_order(db, audit, clock):
    service = PurchasingService(db, audit, clock)
    order = service.create(PurchaseOrderCreate(supplier_id=1, branch_id=1, items=[{"product_id": 1, "quantity": 5}]))
    with pytest.raises(InvalidStateTransitionError):
        service.receive(order.id)


def test_cancelled_order_cannot_be_approved(db, audit, clock):
    service = PurchasingService(db, audit, clock)
    order = service.create(PurchaseOrderCreate(supplier_id=1, branch_id=1, items=[{"product_id": 1, "quantity": 5}]))
    service.cancel(order.id)
    with pytest.raises(InvalidStateTransitionError):
        service.approve(order.id)


def test_order_rejects_products_from_another_supplier(db, audit, clock):
    with pytest.raises(BusinessRuleError, match="no es suministrado"):
        PurchasingService(db, audit, clock).create(PurchaseOrderCreate(supplier_id=1, branch_id=1, items=[{"product_id": 3, "quantity": 5}]))


def test_order_rejects_past_expected_date(db, audit, clock):
    from datetime import timedelta

    with pytest.raises(BusinessRuleError, match="pasado"):
        PurchasingService(db, audit, clock).create(PurchaseOrderCreate(
            supplier_id=1, branch_id=1, expected_date=clock.today() - timedelta(days=1), items=[{"product_id": 1, "quantity": 5}]))


# ------------------------------------------------------------------ catálogo
def new_product(**overrides):
    data = {"sku": "LAC-050", "name": "Kumis", "category_id": 1, "supplier_id": 1, "unit_cost": 1000, "unit_price": 1500, "min_stock": 5}
    return ProductCreate(**{**data, **overrides})


def test_create_product_registers_zero_stock_in_every_branch(db, audit):
    product = ProductService(db, audit).create(new_product())
    assert stock(db, 1, product.id) == 0 and stock(db, 2, product.id) == 0


def test_duplicated_sku_is_rejected(db, audit):
    with pytest.raises(ConflictError):
        ProductService(db, audit).create(new_product(sku="LAC-001"))


def test_price_must_exceed_cost_on_create_and_update(db, audit):
    with pytest.raises(ValueError, match="precio de venta"):
        new_product(unit_price=900)
    with pytest.raises(BusinessRuleError):
        ProductService(db, audit).update(1, ProductUpdate(unit_price=2500))


def test_product_with_sales_cannot_be_deleted(db, audit):
    with pytest.raises(BusinessRuleError, match="desactívelo"):
        ProductService(db, audit).delete(1)


def test_product_without_history_can_be_deleted(db, audit):
    service = ProductService(db, audit)
    product = service.create(new_product())
    service.delete(product.id)
    with pytest.raises(NotFoundError):
        service.get(product.id)

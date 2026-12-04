"""Fixtures de pruebas: bases SQLite en memoria, reloj fijo y cliente HTTP de la API."""
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.clock import FixedClock
from backend.app.core.config import Settings
from backend.app.core.database import init_db
from backend.app.models import (
    Branch, Category, Customer, Inventory, Product, PurchaseOrder, PurchaseOrderItem,
    PurchaseOrderStatus, Sale, SaleItem, Supplier,
)
from backend.app.services.audit import AuditService

NOW = datetime(2026, 12, 4, 18, 0)
TODAY = NOW.date()


def make_session() -> Session:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    init_db(engine)
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(NOW)


@pytest.fixture
def settings() -> Settings:
    return Settings(_env_file=None, anthropic_api_key="", google_api_key="", low_rotation_threshold=0.2, stockout_coverage_days=7)


@pytest.fixture
def audit(db, clock) -> AuditService:
    return AuditService(db, clock)


@pytest.fixture
def db() -> Session:
    """Dataset pequeño y conocido para verificar cálculos a mano.

    Sucursal 1 (Centro), sucursal 2 (Norte). Proveedor 1 (entrega 2 días).
    Productos: Leche (costo 3000, precio 4000, mínimo 10)
               Arroz (costo 2000, precio 3000, mínimo 5)
               Quinua (costo 8000, precio 12000, mínimo 2)
    """
    session = make_session()
    centro, norte = Branch(name="Centro", city="Medellín", address="A"), Branch(name="Norte", city="Bello", address="B")
    cat = Category(name="Abarrotes")
    supplier = Supplier(name="Proveedor Uno", nit="900000001-1", email="p@x.example", phone="6040000000", lead_time_days=2)
    other_supplier = Supplier(name="Proveedor Dos", nit="900000002-2", email="d@x.example", phone="6040000001", lead_time_days=5)
    session.add_all([centro, norte, cat, supplier, other_supplier])
    session.flush()
    leche = Product(sku="LAC-001", name="Leche", category_id=cat.id, supplier_id=supplier.id,
                    unit_cost=Decimal(3000), unit_price=Decimal(4000), min_stock=10)
    arroz = Product(sku="GRA-001", name="Arroz", category_id=cat.id, supplier_id=supplier.id,
                    unit_cost=Decimal(2000), unit_price=Decimal(3000), min_stock=5)
    quinua = Product(sku="GRA-002", name="Quinua", category_id=cat.id, supplier_id=other_supplier.id,
                     unit_cost=Decimal(8000), unit_price=Decimal(12000), min_stock=2)
    ana = Customer(document="1000001", full_name="Ana Prueba", email="ana@x.example", phone="3000000001")
    luis = Customer(document="1000002", full_name="Luis Prueba", email="luis@x.example", phone="3000000002")
    session.add_all([leche, arroz, quinua, ana, luis])
    session.flush()
    # Existencias: Centro leche 20, arroz 0 (agotado), quinua 50; Norte leche 4 (bajo mínimo), arroz 30, quinua 50
    for branch, qty in ((centro, (20, 0, 50)), (norte, (4, 30, 50))):
        for product, q in zip((leche, arroz, quinua), qty):
            session.add(Inventory(branch_id=branch.id, product_id=product.id, quantity=q))

    def sale(branch, customer, when, lines):
        s = Sale(branch_id=branch.id, customer_id=customer.id if customer else None, created_at=when,
                 total=Decimal(0), total_cost=Decimal(0))
        for product, qty in lines:
            s.items.append(SaleItem(product_id=product.id, quantity=qty, unit_price=product.unit_price, unit_cost=product.unit_cost))
            s.total += product.unit_price * qty
            s.total_cost += product.unit_cost * qty
        session.add(s)

    # Periodo de 30 días que termina hoy: 3 ventas → total 4*4000 + 2*3000 + 1*4000 = 26 000; costo 18 000
    sale(centro, ana, NOW - timedelta(days=1), [(leche, 4), (arroz, 2)])   # 22 000 / costo 16 000
    sale(centro, ana, NOW - timedelta(days=2), [(leche, 1)])               #  4 000 / costo  3 000
    sale(norte, luis, NOW - timedelta(days=3), [])                         #      0 (sin líneas)
    # Periodo anterior: 1 venta de 10 000
    sale(norte, None, NOW - timedelta(days=40), [(arroz, 2), (leche, 1)])  # 10 000 / costo 7 000

    # Órdenes: una recibida a tiempo, una recibida tarde, una pendiente vencida (todas con fecha en el periodo)
    def order(status, expected, received=None):
        o = PurchaseOrder(supplier_id=supplier.id, branch_id=centro.id, status=status, created_at=NOW - timedelta(days=15),
                          expected_date=expected, received_date=received)
        o.items.append(PurchaseOrderItem(product_id=leche.id, quantity=10, unit_cost=leche.unit_cost))
        session.add(o)

    order(PurchaseOrderStatus.RECEIVED, TODAY - timedelta(days=10), TODAY - timedelta(days=10))
    order(PurchaseOrderStatus.RECEIVED, TODAY - timedelta(days=8), TODAY - timedelta(days=6))
    order(PurchaseOrderStatus.PENDING, TODAY - timedelta(days=1))
    session.commit()
    yield session
    session.close()


@pytest.fixture(scope="session")
def seeded_session() -> Session:
    """Base con el dataset de demostración completo (solo lectura en las pruebas que la usan)."""
    from backend.seed import seed

    session = make_session()
    seed(session, FixedClock(NOW))
    yield session
    session.close()


@pytest.fixture
def client(seeded_session, settings):
    from backend.app.api import deps
    from backend.app.core.config import get_settings
    from backend.app.core.database import get_db
    from backend.app.main import create_app

    app = create_app()
    app.dependency_overrides[get_db] = lambda: seeded_session
    app.dependency_overrides[deps.get_clock] = lambda: FixedClock(NOW)
    app.dependency_overrides[deps.get_llm] = lambda: None
    app.dependency_overrides[get_settings] = lambda: settings
    with TestClient(app) as test_client:
        yield test_client


def period(days: int = 30, branch_id: int | None = None):
    from backend.app.schemas.common import PeriodFilter

    return PeriodFilter(start=TODAY - timedelta(days=days - 1), end=TODAY, branch_id=branch_id)


def as_date(value: str) -> date:
    return date.fromisoformat(value)

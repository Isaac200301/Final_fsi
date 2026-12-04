"""Carga de datos de demostración ficticios y coherentes.

Uso:  python -m backend.seed            (crea las tablas y carga datos si la base está vacía)
      python -m backend.seed --reset    (borra todo y vuelve a cargar)

Los datos son deterministas (semilla fija), por lo que los KPI son reproducibles.
Todas las personas, empresas y documentos son inventados.
"""
import argparse
import random
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.clock import Clock, SystemClock
from backend.app.core.database import Base, SessionLocal, engine, init_db
from backend.app.models import (
    Branch, Category, Customer, Inventory, Product, PurchaseOrder, PurchaseOrderItem,
    PurchaseOrderStatus as Status, Sale, SaleItem, Supplier,
)

HISTORY_DAYS = 120

BRANCHES = [
    # nombre, ciudad, dirección, factor de tráfico, tendencia (crecimiento total en el histórico)
    ("MercaRío Laureles", "Medellín", "Cra 76 # 33-10", 1.25, 0.05),
    ("MercaRío Envigado", "Envigado", "Cl 38 Sur # 43-20", 1.00, 0.20),
    ("MercaRío Bello", "Bello", "Cra 50 # 45-12", 0.85, -0.60),
    ("MercaRío Rionegro", "Rionegro", "Cl 49 # 50-30", 0.65, 1.20),
]

SUPPLIERS = [
    ("Lácteos del Valle S.A.S.", "900111222-1", "pedidos@lacteosvalle.example", "6045550101", 2),
    ("Granos y Cereales Andinos Ltda.", "900222333-2", "ventas@granosandinos.example", "6045550102", 4),
    ("Distribuidora Fruver La Huerta", "900333444-3", "huerta@fruver.example", "6045550103", 1),
    ("Cárnicos Santa Elena S.A.", "900444555-4", "comercial@santaelena.example", "6045550104", 2),
    ("Aseo Hogar Express S.A.S.", "900555666-5", "pedidos@aseohogar.example", "6045550105", 6),
    ("Bebidas y Snacks del Norte", "900666777-6", "norte@bebidas.example", "6045550106", 3),
]

# sku, nombre, categoría, proveedor (índice), costo, precio, mínimo, popularidad, tendencia
PRODUCTS = [
    ("LAC-001", "Leche entera 1 L", "Lácteos", 0, 3200, 4300, 40, 10.0, 0.10),
    ("LAC-002", "Yogur natural 1 L", "Lácteos", 0, 5200, 7400, 20, 4.0, 0.35),
    ("LAC-003", "Queso campesino 500 g", "Lácteos", 0, 9800, 13900, 15, 3.5, 0.0),
    ("LAC-004", "Mantequilla 250 g", "Lácteos", 0, 6100, 8600, 12, 2.0, -0.10),
    ("LAC-005", "Kumis 1 L", "Lácteos", 0, 4800, 6500, 15, 1.2, -0.30),
    ("GRA-001", "Arroz blanco 1 kg", "Granos", 1, 3300, 4600, 50, 9.0, 0.0),
    ("GRA-002", "Fríjol cargamanto 500 g", "Granos", 1, 4900, 6900, 25, 4.0, 0.05),
    ("GRA-003", "Lenteja 500 g", "Granos", 1, 2800, 3900, 20, 3.0, 0.0),
    ("GRA-004", "Avena en hojuelas 500 g", "Granos", 1, 3100, 4500, 15, 2.5, 0.25),
    ("GRA-005", "Quinua 500 g", "Granos", 1, 9500, 14500, 8, 0.25, 0.0),
    ("GRA-006", "Pasta spaghetti 500 g", "Granos", 1, 2600, 3800, 30, 5.0, 0.0),
    ("FRU-001", "Banano kg", "Frutas y verduras", 2, 1900, 2900, 40, 8.0, 0.0),
    ("FRU-002", "Tomate chonto kg", "Frutas y verduras", 2, 2700, 4200, 30, 6.0, 0.10),
    ("FRU-003", "Papa pastusa kg", "Frutas y verduras", 2, 1800, 2800, 50, 7.0, 0.0),
    ("FRU-004", "Aguacate hass und", "Frutas y verduras", 2, 2400, 3900, 30, 5.5, 0.50),
    ("FRU-005", "Cebolla cabezona kg", "Frutas y verduras", 2, 2100, 3300, 25, 4.0, 0.0),
    ("FRU-006", "Fresa 500 g", "Frutas y verduras", 2, 4200, 6500, 10, 1.0, -0.20),
    ("CAR-001", "Pechuga de pollo kg", "Carnes", 3, 13500, 18900, 20, 5.0, 0.15),
    ("CAR-002", "Carne molida res kg", "Carnes", 3, 17800, 24500, 15, 3.5, 0.0),
    ("CAR-003", "Huevos AA x30", "Carnes", 3, 13200, 17900, 25, 6.5, 0.10),
    ("CAR-004", "Lomo de cerdo kg", "Carnes", 3, 16200, 22900, 10, 2.0, -0.05),
    ("CAR-005", "Salchicha ranchera 500 g", "Carnes", 3, 7800, 11200, 10, 1.5, 0.0),
    ("ASE-001", "Detergente en polvo 1 kg", "Aseo", 4, 8900, 12900, 20, 3.0, 0.0),
    ("ASE-002", "Jabón de loza 500 g", "Aseo", 4, 3200, 4900, 20, 3.5, 0.0),
    ("ASE-003", "Papel higiénico x12", "Aseo", 4, 14500, 19900, 15, 3.0, 0.10),
    ("ASE-004", "Limpiador multiusos 1 L", "Aseo", 4, 5600, 8200, 10, 1.5, 0.0),
    ("ASE-005", "Suavizante ropa 2 L", "Aseo", 4, 11800, 16500, 8, 0.4, -0.20),
    ("BEB-001", "Gaseosa cola 1.5 L", "Bebidas", 5, 3900, 5600, 40, 7.5, 0.0),
    ("BEB-002", "Agua sin gas 600 ml", "Bebidas", 5, 900, 1800, 50, 6.0, 0.20),
    ("BEB-003", "Jugo de naranja 1 L", "Bebidas", 5, 4300, 6200, 15, 2.5, 0.0),
    ("BEB-004", "Café molido 500 g", "Bebidas", 5, 11200, 16400, 20, 4.5, 0.15),
    ("BEB-005", "Bebida energizante 473 ml", "Bebidas", 5, 4100, 6300, 10, 1.5, 0.60),
    ("SNA-001", "Papas fritas 150 g", "Snacks", 5, 3600, 5400, 20, 4.0, 0.0),
    ("SNA-002", "Galletas de soda x9", "Snacks", 5, 2900, 4300, 20, 3.0, 0.0),
    ("SNA-003", "Chocolatina 40 g", "Snacks", 5, 1200, 2200, 30, 4.5, 0.10),
    ("SNA-004", "Mix de frutos secos 200 g", "Snacks", 5, 8900, 13500, 6, 0.3, 0.0),
]

FIRST_NAMES = ["Andrés", "Camila", "Juan", "Valentina", "Santiago", "Laura", "Felipe", "Daniela", "Mateo",
               "Sara", "Sebastián", "Mariana", "Tomás", "Isabela", "Julián", "Manuela", "David", "Paula"]
LAST_NAMES = ["Restrepo", "Gómez", "Zapata", "Ospina", "Arango", "Mejía", "Correa", "Vélez", "Henao",
              "Salazar", "Montoya", "Cardona", "Agudelo", "Villa", "Muñoz", "Quintero"]


def _is_empty(session: Session) -> bool:
    return (session.scalar(select(func.count(Branch.id))) or 0) == 0


def seed(session: Session, clock: Clock | None = None, rng_seed: int = 42) -> None:
    clock = clock or SystemClock()
    rng = random.Random(rng_seed)
    today = clock.today()
    start_day = today - timedelta(days=HISTORY_DAYS)

    branches = [Branch(name=n, city=c, address=a, active=True) for n, c, a, _, _ in BRANCHES]
    session.add_all(branches)
    categories = {name: Category(name=name) for name in dict.fromkeys(p[2] for p in PRODUCTS)}
    session.add_all(categories.values())
    suppliers = [Supplier(name=n, nit=nit, email=e, phone=ph, lead_time_days=lt, active=True)
                 for n, nit, e, ph, lt in SUPPLIERS]
    session.add_all(suppliers)
    session.flush()

    products = []
    for sku, name, cat, sup, cost, price, min_stock, _, _ in PRODUCTS:
        products.append(Product(sku=sku, name=name, category_id=categories[cat].id, supplier_id=suppliers[sup].id,
                                unit_cost=Decimal(cost), unit_price=Decimal(price), min_stock=min_stock, active=True))
    session.add_all(products)

    customers = []
    for i in range(600):
        first, last1, last2 = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES), rng.choice(LAST_NAMES)
        customers.append(Customer(document=str(1_000_000_000 + i * 7919), full_name=f"{first} {last1} {last2}",
                                  email=f"cliente{i + 1:03d}@correo.example", phone=f"300{rng.randint(1000000, 9999999)}"))
    session.add_all(customers)
    session.flush()

    # Clientes con frecuencia de compra muy desigual (pocos muy frecuentes, muchos ocasionales).
    customer_weights = [1 / (i + 1) ** 0.3 for i in range(len(customers))]
    popularity = [p[7] for p in PRODUCTS]
    sold_units = {(b.id, p.id): 0 for b in branches for p in products}
    recent_units = dict(sold_units)

    # ---------------------------------------------------------------- ventas históricas
    for day_offset in range(HISTORY_DAYS):
        day = start_day + timedelta(days=day_offset + 1)
        progress = day_offset / HISTORY_DAYS
        weekend = 1.3 if day.weekday() >= 4 else 1.0
        for b_index, branch in enumerate(branches):
            traffic, trend = BRANCHES[b_index][3], BRANCHES[b_index][4]
            n_sales = max(1, int(rng.gauss(16, 3) * traffic * weekend * (1 + trend * progress)))
            weights = [w * (1 + PRODUCTS[i][8] * progress) for i, w in enumerate(popularity)]
            for _ in range(n_sales):
                moment = datetime.combine(day, datetime.min.time()) + timedelta(minutes=rng.randint(7 * 60, 21 * 60))
                if moment > clock.now():  # nunca se generan ventas posteriores al momento actual
                    continue
                customer = rng.choices(customers, weights=customer_weights)[0] if rng.random() < 0.55 else None
                lines = sorted(set(rng.choices(range(len(products)), weights=weights, k=rng.randint(1, 5))))
                sale = Sale(branch_id=branch.id, customer_id=customer.id if customer else None, created_at=moment,
                            total=Decimal(0), total_cost=Decimal(0))
                for idx in lines:
                    product = products[idx]
                    qty = rng.choices([1, 2, 3, 4], weights=[60, 25, 10, 5])[0]
                    sale.items.append(SaleItem(product_id=product.id, quantity=qty,
                                               unit_price=product.unit_price, unit_cost=product.unit_cost))
                    sale.total += product.unit_price * qty
                    sale.total_cost += product.unit_cost * qty
                    sold_units[(branch.id, product.id)] += qty
                    if day > today - timedelta(days=30):
                        recent_units[(branch.id, product.id)] += qty
                session.add(sale)
    session.flush()

    # ---------------------------------------------------------------- existencias actuales
    for branch in branches:
        for p_index, product in enumerate(products):
            daily = recent_units[(branch.id, product.id)] / 30
            roll = rng.random()
            if PRODUCTS[p_index][7] < 0.5:            # baja rotación: exceso de inventario
                qty = rng.randint(60, 120)
            elif roll < 0.07:                          # agotado
                qty = 0
            elif roll < 0.18:                          # por debajo del mínimo
                qty = rng.randint(1, max(1, product.min_stock - 1))
            elif roll < 0.28:                          # cobertura de pocos días
                qty = max(product.min_stock, int(daily * rng.uniform(2, 5)))
            else:
                qty = max(product.min_stock + 5, int(daily * rng.uniform(12, 30)))
            session.add(Inventory(branch_id=branch.id, product_id=product.id, quantity=qty))

    # ---------------------------------------------------------------- órdenes de compra
    now = clock.now()
    for week in range(HISTORY_DAYS // 7):
        for branch in branches:
            supplier = rng.choice(suppliers)
            supplier_products = [p for p in products if p.supplier_id == supplier.id]
            created = datetime.combine(start_day + timedelta(days=week * 7 + rng.randint(0, 3)), datetime.min.time()) + timedelta(hours=9)
            expected = created.date() + timedelta(days=supplier.lead_time_days)
            if expected >= today:
                continue
            delay = rng.choices([0, -1, 1, 2, 4], weights=[60, 15, 12, 8, 5])[0]
            order = PurchaseOrder(supplier_id=supplier.id, branch_id=branch.id, status=Status.RECEIVED,
                                  created_at=created, expected_date=expected,
                                  received_date=min(today, expected + timedelta(days=delay)),
                                  created_by="compras", notes="Reposición semanal")
            for product in rng.sample(supplier_products, k=min(3, len(supplier_products))):
                order.items.append(PurchaseOrderItem(product_id=product.id, quantity=rng.randint(20, 80),
                                                     unit_cost=product.unit_cost))
            session.add(order)

    open_orders = [  # (proveedor, sucursal, días desde hoy para la fecha esperada, estado)
        (0, 0, 2, Status.PENDING), (1, 1, -3, Status.PENDING), (3, 2, 1, Status.PENDING),
        (4, 3, -1, Status.PENDING), (5, 0, 3, Status.PENDING), (2, 1, 1, Status.DRAFT),
    ]
    for sup, br, days, status in open_orders:
        supplier = suppliers[sup]
        order = PurchaseOrder(supplier_id=supplier.id, branch_id=branches[br].id, status=status,
                              created_at=now - timedelta(days=supplier.lead_time_days), expected_date=today + timedelta(days=days),
                              created_by="compras", notes="Pedido en curso")
        for product in [p for p in products if p.supplier_id == supplier.id][:2]:
            order.items.append(PurchaseOrderItem(product_id=product.id, quantity=rng.randint(30, 60),
                                                 unit_cost=product.unit_cost))
        session.add(order)
    session.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description="Carga datos de demostración del ERP")
    parser.add_argument("--reset", action="store_true", help="Elimina y recrea todas las tablas antes de cargar")
    args = parser.parse_args()
    if args.reset:
        Base.metadata.drop_all(bind=engine)
    init_db()
    with SessionLocal() as session:
        if not _is_empty(session):
            print("La base de datos ya tiene datos. Use --reset para recargarla.")
            return
        seed(session)
        print(f"Datos cargados: {session.scalar(select(func.count(Sale.id)))} ventas, "
              f"{session.scalar(select(func.count(Product.id)))} productos, "
              f"{session.scalar(select(func.count(PurchaseOrder.id)))} órdenes de compra.")


if __name__ == "__main__":
    main()

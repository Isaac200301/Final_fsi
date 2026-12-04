"""Consultas analíticas del negocio.

Es la única fuente de cálculo para el dashboard, los reportes, el chatbot y los agentes de IA,
de modo que todas las cifras que muestra el sistema son consistentes y verificables.
"""
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import Select, and_, func, select
from sqlalchemy.orm import Session

from backend.app.core.clock import Clock, SystemClock
from backend.app.core.config import Settings, get_settings
from backend.app.core.text import normalize
from backend.app.models import (
    Branch, Category, Customer, Inventory, Product, PurchaseOrder, PurchaseOrderItem,
    PurchaseOrderStatus as Status, Sale, SaleItem, Supplier,
)
from backend.app.schemas.common import PeriodFilter


SEVERITY = {"AGOTADO": 3, "BAJO_MINIMO": 2, "RIESGO": 1, "OK": 0}


def _money(value) -> float:
    return round(float(value or 0), 2)


def _pct(numerator: float, denominator: float) -> float:
    return round(numerator / denominator * 100, 2) if denominator else 0.0


@dataclass(frozen=True)
class StockRisk:
    branch_id: int
    branch: str
    product_id: int
    sku: str
    product: str
    supplier_id: int
    supplier: str
    stock: int
    min_stock: int
    unit_cost: float
    units_sold: int
    avg_daily_demand: float
    coverage_days: float | None
    incoming_units: int
    status: str  # AGOTADO | BAJO_MINIMO | RIESGO | OK
    recommended_qty: int
    priority_score: float  # impacto: utilidad bruta diaria en riesgo (COP); ordena dentro de cada nivel

    def to_dict(self) -> dict:
        return asdict(self)


class AnalyticsService:
    def __init__(self, session: Session, settings: Settings | None = None, clock: Clock | None = None):
        self._db = session
        self._settings = settings or get_settings()
        self._clock = clock or SystemClock()

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _sales_in(stmt: Select, f: PeriodFilter) -> Select:
        stmt = stmt.where(Sale.created_at >= f.start_dt, Sale.created_at < f.end_dt_exclusive)
        if f.branch_id:
            stmt = stmt.where(Sale.branch_id == f.branch_id)
        return stmt

    @staticmethod
    def previous_period(f: PeriodFilter) -> PeriodFilter:
        return PeriodFilter(start=f.start - timedelta(days=f.days), end=f.start - timedelta(days=1), branch_id=f.branch_id)

    # ------------------------------------------------------------------ ventas
    def sales_summary(self, f: PeriodFilter) -> dict:
        stmt = self._sales_in(select(func.count(Sale.id), func.sum(Sale.total), func.sum(Sale.total_cost)), f)
        count, revenue, cost = self._db.execute(stmt).one()
        revenue, cost = _money(revenue), _money(cost)
        return {
            "sales_count": int(count or 0),
            "revenue": revenue,
            "cost_of_goods_sold": cost,
            "gross_profit": round(revenue - cost, 2),
            "gross_margin_pct": _pct(revenue - cost, revenue),
            "avg_ticket": round(revenue / count, 2) if count else 0.0,
        }

    def sales_by_day(self, f: PeriodFilter) -> list[dict]:
        day = func.date(Sale.created_at)
        stmt = self._sales_in(select(day, func.count(Sale.id), func.sum(Sale.total)).group_by(day), f)
        by_day = {str(d): (int(c), _money(r)) for d, c, r in self._db.execute(stmt)}
        result = []
        for offset in range(f.days):
            current = (f.start + timedelta(days=offset)).isoformat()
            count, revenue = by_day.get(current, (0, 0.0))
            result.append({"date": current, "sales_count": count, "revenue": revenue})
        return result

    def sales_by_branch(self, f: PeriodFilter) -> list[dict]:
        joined = and_(Sale.branch_id == Branch.id, Sale.created_at >= f.start_dt, Sale.created_at < f.end_dt_exclusive)
        stmt = (select(Branch.id, Branch.name, Branch.city, func.count(Sale.id), func.coalesce(func.sum(Sale.total), 0))
                .outerjoin(Sale, joined).group_by(Branch.id).order_by(func.coalesce(func.sum(Sale.total), 0).desc()))
        if f.branch_id:
            stmt = stmt.where(Branch.id == f.branch_id)
        return [
            {"branch_id": bid, "branch": name, "city": city, "sales_count": int(count),
             "revenue": _money(revenue), "avg_ticket": round(float(revenue) / count, 2) if count else 0.0}
            for bid, name, city, count, revenue in self._db.execute(stmt)
        ]

    def sales_by_category(self, f: PeriodFilter) -> list[dict]:
        revenue = func.sum(SaleItem.quantity * SaleItem.unit_price)
        stmt = (select(Category.name, func.sum(SaleItem.quantity), revenue)
                .join(SaleItem.sale).join(SaleItem.product).join(Product.category)
                .group_by(Category.name).order_by(revenue.desc()))
        stmt = self._sales_in(stmt, f)
        return [{"category": name, "units": int(units), "revenue": _money(rev)} for name, units, rev in self._db.execute(stmt)]

    def product_performance(self, f: PeriodFilter) -> list[dict]:
        """Unidades, ingresos, costo y margen por producto activo (incluye productos sin ventas)."""
        units = func.sum(SaleItem.quantity)
        revenue = func.sum(SaleItem.quantity * SaleItem.unit_price)
        cost = func.sum(SaleItem.quantity * SaleItem.unit_cost)
        stmt = self._sales_in(select(SaleItem.product_id, units, revenue, cost).join(SaleItem.sale)
                              .group_by(SaleItem.product_id), f)
        sold = {pid: (int(u), float(r), float(c)) for pid, u, r, c in self._db.execute(stmt)}
        stock = self._stock_by_product(f.branch_id)
        rows = []
        for product in self._db.scalars(select(Product).where(Product.active.is_(True))).unique():
            u, r, c = sold.get(product.id, (0, 0.0, 0.0))
            rows.append({
                "product_id": product.id, "sku": product.sku, "product": product.name,
                "category": product.category.name, "units_sold": u, "revenue": round(r, 2),
                "gross_profit": round(r - c, 2), "gross_margin_pct": _pct(r - c, r),
                "stock": stock.get(product.id, 0),
            })
        return rows

    def top_products(self, f: PeriodFilter, limit: int = 10, ascending: bool = False, metric: str = "units_sold") -> list[dict]:
        if metric not in {"units_sold", "revenue", "gross_profit"}:
            raise ValueError("La métrica debe ser units_sold, revenue o gross_profit")
        rows = sorted(self.product_performance(f), key=lambda r: r[metric], reverse=not ascending)
        return rows[:max(1, min(limit, 50))]

    def period_comparison(self, f: PeriodFilter) -> dict:
        """Compara el periodo con el periodo anterior de igual duración (tendencias)."""
        previous = self.previous_period(f)
        current_summary, previous_summary = self.sales_summary(f), self.sales_summary(previous)
        prev_branch = {b["branch_id"]: b["revenue"] for b in self.sales_by_branch(previous)}
        prev_products = {p["product_id"]: p["units_sold"] for p in self.product_performance(previous)}

        def growth(cur: float, prev: float) -> float | None:
            return round((cur - prev) / prev * 100, 2) if prev else None

        branches = [{**b, "previous_revenue": prev_branch.get(b["branch_id"], 0.0),
                     "growth_pct": growth(b["revenue"], prev_branch.get(b["branch_id"], 0.0))}
                    for b in self.sales_by_branch(f)]
        products = []
        for p in self.product_performance(f):
            prev_units = prev_products.get(p["product_id"], 0)
            products.append({"product_id": p["product_id"], "product": p["product"], "category": p["category"],
                             "units_sold": p["units_sold"], "previous_units": prev_units,
                             "growth_pct": growth(p["units_sold"], prev_units)})
        movers = [p for p in products if p["growth_pct"] is not None and p["previous_units"] >= 5]
        movers.sort(key=lambda p: p["growth_pct"], reverse=True)
        return {
            "current_period": {"start": f.start.isoformat(), "end": f.end.isoformat(), **current_summary},
            "previous_period": {"start": previous.start.isoformat(), "end": previous.end.isoformat(), **previous_summary},
            "revenue_growth_pct": growth(current_summary["revenue"], previous_summary["revenue"]),
            "branches": branches,
            "rising_products": movers[:5],
            "falling_products": list(reversed(movers[-5:])),
        }

    # ------------------------------------------------------------------ inventario
    def _stock_by_product(self, branch_id: int | None) -> dict[int, int]:
        stmt = select(Inventory.product_id, func.sum(Inventory.quantity)).group_by(Inventory.product_id)
        if branch_id:
            stmt = stmt.where(Inventory.branch_id == branch_id)
        return {pid: int(q or 0) for pid, q in self._db.execute(stmt)}

    def _incoming_units(self) -> dict[tuple[int, int], int]:
        stmt = (select(PurchaseOrder.branch_id, PurchaseOrderItem.product_id, func.sum(PurchaseOrderItem.quantity))
                .join(PurchaseOrderItem.order)
                .where(PurchaseOrder.status.in_([Status.DRAFT, Status.PENDING]))
                .group_by(PurchaseOrder.branch_id, PurchaseOrderItem.product_id))
        return {(b, p): int(q) for b, p, q in self._db.execute(stmt)}

    def stock_risks(self, f: PeriodFilter, only_at_risk: bool = True) -> list[StockRisk]:
        """Evalúa cada par sucursal-producto: demanda diaria, días de cobertura y cantidad sugerida.

        Criterios (en orden de severidad):
          AGOTADO      existencias = 0
          BAJO_MINIMO  existencias < inventario mínimo
          RIESGO       días de cobertura < STOCKOUT_COVERAGE_DAYS
        Cantidad sugerida = demanda diaria × (tiempo de entrega + días de cobertura objetivo) + mínimo
                            − existencias − unidades ya pedidas.
        """
        sold_stmt = (select(Sale.branch_id, SaleItem.product_id, func.sum(SaleItem.quantity))
                     .join(SaleItem.sale).group_by(Sale.branch_id, SaleItem.product_id))
        sold = {(b, p): int(q) for b, p, q in self._db.execute(self._sales_in(sold_stmt, f))}
        incoming = self._incoming_units()
        target_days = self._settings.stockout_coverage_days

        stmt = select(Inventory).join(Inventory.product).where(Product.active.is_(True))
        if f.branch_id:
            stmt = stmt.where(Inventory.branch_id == f.branch_id)
        risks = []
        for inv in self._db.scalars(stmt).unique():
            product = inv.product
            units = sold.get((inv.branch_id, product.id), 0)
            daily = units / f.days
            coverage = round(inv.quantity / daily, 1) if daily else None
            if inv.quantity == 0:
                status = "AGOTADO"
            elif inv.quantity < product.min_stock:
                status = "BAJO_MINIMO"
            elif coverage is not None and coverage < target_days:
                status = "RIESGO"
            else:
                status = "OK"
            pending = incoming.get((inv.branch_id, product.id), 0)
            needed = daily * (product.supplier.lead_time_days + target_days) + product.min_stock
            recommended = max(0, round(needed - inv.quantity - pending))
            # Impacto = utilidad bruta diaria en riesgo (demanda diaria × margen unitario).
            priority = round(daily * float(product.unit_price - product.unit_cost), 2)
            if only_at_risk and status == "OK":
                continue
            risks.append(StockRisk(
                branch_id=inv.branch_id, branch=inv.branch.name, product_id=product.id, sku=product.sku,
                product=product.name, supplier_id=product.supplier_id, supplier=product.supplier.name,
                stock=inv.quantity, min_stock=product.min_stock, unit_cost=_money(product.unit_cost), units_sold=units,
                avg_daily_demand=round(daily, 2), coverage_days=coverage, incoming_units=pending,
                status=status, recommended_qty=recommended, priority_score=priority,
            ))
        # Primero la severidad; dentro de cada nivel, el mayor impacto.
        risks.sort(key=lambda r: (SEVERITY[r.status], r.priority_score), reverse=True)
        return risks

    def low_rotation_products(self, f: PeriodFilter) -> list[dict]:
        """Productos cuya proporción de venta = vendidas / (vendidas + existencias) < umbral."""
        threshold = self._settings.low_rotation_threshold
        rows = []
        for p in self.product_performance(f):
            available = p["units_sold"] + p["stock"]
            sell_through = p["units_sold"] / available if available else 0.0
            if available and sell_through < threshold:
                rows.append({**p, "sell_through": round(sell_through, 3)})
        rows.sort(key=lambda r: r["sell_through"])
        return rows

    def inventory_value(self, branch_id: int | None = None) -> float:
        stmt = select(func.sum(Inventory.quantity * Product.unit_cost)).join(Inventory.product)
        if branch_id:
            stmt = stmt.where(Inventory.branch_id == branch_id)
        return _money(self._db.scalar(stmt))

    def inventory_turnover(self, f: PeriodFilter) -> dict:
        """Rotación = costo de lo vendido / inventario promedio ((inicial + final) / 2), a costo actual.

        El inventario inicial y final del periodo se reconstruyen desde las existencias actuales
        sumando lo vendido y restando lo recibido después de cada fecha de corte.
        """
        now_value = self.inventory_value(f.branch_id)
        end_cut = f.end_dt_exclusive
        start_cut = f.start_dt
        sold_after_end = self._movement_value_sold(end_cut, None, f.branch_id)
        received_after_end = self._movement_value_received(f.end + timedelta(days=1), None, f.branch_id)
        end_value = now_value + sold_after_end - received_after_end
        sold_in = self._movement_value_sold(start_cut, end_cut, f.branch_id)
        received_in = self._movement_value_received(f.start, f.end, f.branch_id)
        start_value = end_value + sold_in - received_in
        avg_value = (start_value + end_value) / 2
        cogs = self.sales_summary(f)["cost_of_goods_sold"]
        return {
            "cost_of_goods_sold": cogs,
            "start_inventory_value": round(start_value, 2),
            "end_inventory_value": round(end_value, 2),
            "avg_inventory_value": round(avg_value, 2),
            "turnover": round(cogs / avg_value, 2) if avg_value > 0 else 0.0,
        }

    def _movement_value_sold(self, start: datetime, end: datetime | None, branch_id: int | None) -> float:
        stmt = (select(func.sum(SaleItem.quantity * Product.unit_cost)).join(SaleItem.sale).join(SaleItem.product)
                .where(Sale.created_at >= start))
        if end:
            stmt = stmt.where(Sale.created_at < end)
        if branch_id:
            stmt = stmt.where(Sale.branch_id == branch_id)
        return float(self._db.scalar(stmt) or 0)

    def _movement_value_received(self, start: date, end: date | None, branch_id: int | None) -> float:
        stmt = (select(func.sum(PurchaseOrderItem.quantity * Product.unit_cost))
                .join(PurchaseOrderItem.order).join(PurchaseOrderItem.product)
                .where(PurchaseOrder.status == Status.RECEIVED, PurchaseOrder.received_date >= start))
        if end:
            stmt = stmt.where(PurchaseOrder.received_date <= end)
        if branch_id:
            stmt = stmt.where(PurchaseOrder.branch_id == branch_id)
        return float(self._db.scalar(stmt) or 0)

    # ------------------------------------------------------------------ clientes
    def recurring_customers(self, f: PeriodFilter, limit: int = 20) -> dict:
        purchases = func.count(Sale.id)
        stmt = self._sales_in(
            select(Customer.id, Customer.full_name, purchases, func.sum(Sale.total))
            .join(Sale.customer).group_by(Customer.id).order_by(func.sum(Sale.total).desc()), f)
        rows = [{"customer_id": cid, "customer": name, "purchases": int(n), "total_spent": _money(t)}
                for cid, name, n, t in self._db.execute(stmt)]
        recurring = [r for r in rows if r["purchases"] > 1]
        return {
            "identified_customers": len(rows),
            "recurring_customers": len(recurring),
            "recurring_rate_pct": _pct(len(recurring), len(rows)),
            "top_customers": recurring[:limit],
        }

    # ------------------------------------------------------------------ compras
    def pending_orders(self) -> list[dict]:
        today = self._clock.today()
        stmt = (select(PurchaseOrder).where(PurchaseOrder.status.in_([Status.DRAFT, Status.PENDING]))
                .order_by(PurchaseOrder.expected_date))
        grouped: dict[int, dict] = {}
        for order in self._db.scalars(stmt).unique():
            entry = grouped.setdefault(order.supplier_id, {
                "supplier_id": order.supplier_id, "supplier": order.supplier.name, "orders": [],
            })
            entry["orders"].append({
                "order_id": order.id, "status": order.status.value, "branch": order.branch.name,
                "expected_date": order.expected_date.isoformat(), "total": _money(order.total),
                "overdue": order.status == Status.PENDING and order.expected_date < today,
            })
        return list(grouped.values())

    def order_fulfillment(self, f: PeriodFilter) -> dict:
        """Órdenes cuya fecha esperada cae en el periodo y ya venció: entregadas a tiempo / que debían entregarse."""
        last_due = min(f.end, self._clock.today())
        stmt = select(PurchaseOrder).where(
            PurchaseOrder.status.in_([Status.PENDING, Status.RECEIVED]),
            PurchaseOrder.expected_date >= f.start, PurchaseOrder.expected_date <= last_due,
        )
        if f.branch_id:
            stmt = stmt.where(PurchaseOrder.branch_id == f.branch_id)
        orders = self._db.scalars(stmt).unique().all()
        on_time = sum(1 for o in orders if o.delivered_on_time)
        late = sum(1 for o in orders if o.status == Status.RECEIVED and not o.delivered_on_time)
        return {"due_orders": len(orders), "on_time": on_time, "late": late,
                "not_delivered": len(orders) - on_time - late, "fulfillment_pct": _pct(on_time, len(orders))}

    # ------------------------------------------------------------------ catálogo
    def branches(self) -> list[dict]:
        return [{"id": b.id, "name": b.name, "city": b.city} for b in self._db.scalars(select(Branch).order_by(Branch.id))]

    def find_products(self, text: str, limit: int = 10) -> list[dict]:
        """Búsqueda por nombre o SKU que ignora mayúsculas y tildes ("cafe" encuentra "Café")."""
        words = normalize(text).split()
        matches = [p for p in self._db.scalars(select(Product).order_by(Product.name)).unique()
                   if all(w in normalize(f"{p.name} {p.sku}") for w in words)][:limit]
        stock_all = self._stock_by_product(None)
        stock_branch: dict[int, dict[str, int]] = defaultdict(dict)
        for inv in self._db.scalars(select(Inventory)).unique():
            stock_branch[inv.product_id][inv.branch.name] = inv.quantity
        return [{
            "product_id": p.id, "sku": p.sku, "product": p.name, "category": p.category.name,
            "supplier": p.supplier.name, "unit_price": _money(p.unit_price), "unit_cost": _money(p.unit_cost),
            "min_stock": p.min_stock, "active": p.active, "total_stock": stock_all.get(p.id, 0),
            "stock_by_branch": stock_branch.get(p.id, {}),
        } for p in matches]

    def active_products_count(self) -> int:
        return int(self._db.scalar(select(func.count(Product.id)).where(Product.active.is_(True))) or 0)

    def suppliers_count(self) -> int:
        return int(self._db.scalar(select(func.count(Supplier.id))) or 0)

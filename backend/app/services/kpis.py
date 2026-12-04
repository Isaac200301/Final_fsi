"""Cálculo de los KPI del dashboard gerencial con su ficha técnica (definición, fórmula y fuente)."""
from dataclasses import asdict, dataclass

from backend.app.schemas.common import PeriodFilter
from backend.app.services.analytics import AnalyticsService


@dataclass(frozen=True)
class Kpi:
    key: str
    name: str
    value: float
    unit: str  # COP | % | unidades | clientes | veces
    definition: str
    formula: str
    source: str
    period: str
    detail: dict
    previous_value: float | None = None

    def to_dict(self) -> dict:
        return asdict(self)


class KpiService:
    def __init__(self, analytics: AnalyticsService):
        self._analytics = analytics

    def compute(self, f: PeriodFilter) -> list[Kpi]:
        a = self._analytics
        period = f"{f.start.isoformat()} a {f.end.isoformat()}" + (f" · sucursal {f.branch_id}" if f.branch_id else " · todas las sucursales")
        previous = a.previous_period(f)
        summary, prev_summary = a.sales_summary(f), a.sales_summary(previous)
        risks = a.stock_risks(f, only_at_risk=False)
        stockouts = [r for r in risks if r.status == "AGOTADO"]
        low_rotation = a.low_rotation_products(f)
        fulfillment = a.order_fulfillment(f)
        customers = a.recurring_customers(f)
        turnover = a.inventory_turnover(f)

        return [
            Kpi("ventas_totales", "Ventas totales", summary["revenue"], "COP",
                "Valor total facturado en el periodo.", "Σ total de las ventas del periodo",
                "Tabla sales (campo total)", period, {"ventas": summary["sales_count"]}, prev_summary["revenue"]),
            Kpi("ticket_promedio", "Ticket promedio", summary["avg_ticket"], "COP",
                "Valor medio de cada venta.", "Ventas totales / número de ventas",
                "Tabla sales", period, {"ventas": summary["sales_count"]}, prev_summary["avg_ticket"]),
            Kpi("margen_bruto", "Margen bruto", summary["gross_margin_pct"], "%",
                "Porcentaje de las ventas que queda después del costo de la mercancía vendida.",
                "(Ventas − costo de productos vendidos) / ventas × 100",
                "Tablas sales (total, total_cost)", period,
                {"utilidad_bruta": summary["gross_profit"], "costo_vendido": summary["cost_of_goods_sold"]},
                prev_summary["gross_margin_pct"]),
            Kpi("nivel_agotamiento", "Nivel de agotamiento",
                round(len(stockouts) / len(risks) * 100, 2) if risks else 0.0, "%",
                "Proporción de referencias (producto-sucursal) activas sin existencias.",
                "Referencias agotadas / referencias activas × 100", "Tablas inventory y products",
                "Existencias actuales", {"agotadas": len(stockouts), "referencias": len(risks)}),
            Kpi("baja_rotacion", "Productos de baja rotación", float(len(low_rotation)), "productos",
                "Productos activos cuya proporción de venta no alcanza el umbral configurado.",
                "Cantidad de productos con vendidas / (vendidas + existencias) < umbral",
                "Tablas sale_items e inventory", period,
                {"umbral": a._settings.low_rotation_threshold, "productos": [p["product"] for p in low_rotation[:10]]}),
            Kpi("cumplimiento_pedidos", "Cumplimiento de pedidos", fulfillment["fulfillment_pct"], "%",
                "Órdenes de compra entregadas a tiempo frente a las que debían entregarse en el periodo.",
                "Pedidos entregados a tiempo / pedidos que debían entregarse × 100",
                "Tabla purchase_orders (expected_date, received_date)", period, fulfillment),
            Kpi("clientes_recurrentes", "Clientes recurrentes", float(customers["recurring_customers"]), "clientes",
                "Clientes identificados con más de una compra en el periodo.",
                "Cantidad de clientes con número de compras > 1", "Tablas sales y customers", period,
                {"identificados": customers["identified_customers"], "tasa_pct": customers["recurring_rate_pct"]}),
            Kpi("rotacion_inventario", "Rotación de inventario", turnover["turnover"], "veces",
                "Número de veces que el inventario promedio se vendió en el periodo.",
                "Costo de productos vendidos / inventario promedio ((inicial + final) / 2)",
                "Tablas sale_items, purchase_orders e inventory", period, turnover),
        ]

    def interpretation(self, kpis: list[Kpi]) -> list[str]:
        """Lectura breve y automática de los resultados (reglas explícitas, sin LLM)."""
        by_key = {k.key: k for k in kpis}
        notes = []
        sales = by_key["ventas_totales"]
        if sales.previous_value:
            change = (sales.value - sales.previous_value) / sales.previous_value * 100
            if abs(change) < 1:
                notes.append(f"Las ventas se mantuvieron estables ({change:+.2f}%) frente al periodo anterior de igual duración.")
            else:
                trend = "crecieron" if change > 0 else "cayeron"
                notes.append(f"Las ventas {trend} {abs(change):.1f}% frente al periodo anterior de igual duración.")
        margin = by_key["margen_bruto"].value
        notes.append(f"El margen bruto es {margin:.1f}%" + (" (saludable para retail de alimentos)." if margin >= 20 else " (por debajo del 20% de referencia)."))
        stock = by_key["nivel_agotamiento"]
        if stock.value > 5:
            notes.append(f"Alerta: {stock.detail['agotadas']} referencias están agotadas ({stock.value:.1f}%). Revise el agente de inventario.")
        else:
            notes.append(f"El nivel de agotamiento ({stock.value:.1f}%) está dentro de lo aceptable (≤ 5%).")
        fulfillment = by_key["cumplimiento_pedidos"]
        if fulfillment.detail["due_orders"]:
            level = "adecuado" if fulfillment.value >= 85 else "bajo: hay proveedores con retrasos"
            notes.append(f"El cumplimiento de pedidos es {fulfillment.value:.1f}% ({level}).")
        low = by_key["baja_rotacion"]
        if low.value:
            notes.append(f"Hay {int(low.value)} productos de baja rotación que inmovilizan capital; considere promociones.")
        return notes

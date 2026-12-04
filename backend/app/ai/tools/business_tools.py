"""Herramientas de negocio expuestas al chatbot y a los agentes.

Todas reutilizan AnalyticsService / KpiService / PurchasingService: la IA consulta exactamente
los mismos cálculos que muestra el dashboard.
"""
from datetime import date, timedelta

from sqlalchemy.orm import Session

from backend.app.ai.tools.registry import Tool, ToolRegistry
from backend.app.core.clock import Clock, SystemClock
from backend.app.repositories.traceability import AgentRunRepository
from backend.app.schemas.common import PeriodFilter
from backend.app.schemas.purchasing import PurchaseOrderCreate
from backend.app.services.analytics import AnalyticsService
from backend.app.services.audit import AuditService
from backend.app.services.kpis import KpiService
from backend.app.services.purchasing import PurchasingService

DEFAULT_PERIOD_DAYS = 30

PERIOD_PROPERTIES = {
    "start": {"type": "string", "description": "Fecha inicial AAAA-MM-DD. Por defecto, hace 29 días."},
    "end": {"type": "string", "description": "Fecha final AAAA-MM-DD (inclusive). Por defecto, hoy."},
    "branch_id": {"type": "integer", "description": "Id de sucursal. Omitir para todas (ver list_branches)."},
}


def _schema(properties: dict | None = None, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": properties or {}, "required": required or [], "additionalProperties": False}


class BusinessToolFactory:
    """Construye el registro completo de herramientas para una sesión de base de datos."""

    def __init__(self, session: Session, clock: Clock | None = None):
        self._clock = clock or SystemClock()
        self._analytics = AnalyticsService(session, clock=self._clock)
        self._kpis = KpiService(self._analytics)
        self._purchasing = PurchasingService(session, AuditService(session, self._clock), self._clock)
        self._agent_runs = AgentRunRepository(session)

    def _period(self, start: str | None = None, end: str | None = None, branch_id: int | None = None) -> PeriodFilter:
        end_date = date.fromisoformat(end) if end else self._clock.today()
        start_date = date.fromisoformat(start) if start else end_date - timedelta(days=DEFAULT_PERIOD_DAYS - 1)
        return PeriodFilter(start=start_date, end=end_date, branch_id=branch_id)

    # ------------------------------------------------------------------ manejadores
    def list_branches(self) -> list[dict]:
        return self._analytics.branches()

    def get_kpis(self, **period) -> dict:
        f = self._period(**period)
        kpis = self._kpis.compute(f)
        return {"periodo": {"start": f.start.isoformat(), "end": f.end.isoformat(), "branch_id": f.branch_id},
                "kpis": [{"nombre": k.name, "valor": k.value, "unidad": k.unit, "formula": k.formula,
                          "valor_periodo_anterior": k.previous_value, "detalle": k.detail} for k in kpis],
                "interpretacion": self._kpis.interpretation(kpis)}

    def get_sales_summary(self, **period) -> dict:
        return self._analytics.sales_summary(self._period(**period))

    def get_sales_by_branch(self, **period) -> list[dict]:
        return self._analytics.sales_by_branch(self._period(**period))

    def get_sales_by_category(self, **period) -> list[dict]:
        return self._analytics.sales_by_category(self._period(**period))

    def get_top_products(self, metric: str = "units_sold", limit: int = 10, ascending: bool = False, **period) -> list[dict]:
        return self._analytics.top_products(self._period(**period), limit=limit, ascending=ascending, metric=metric)

    def compare_periods(self, **period) -> dict:
        return self._analytics.period_comparison(self._period(**period))

    def get_stock_risks(self, status: str | None = None, limit: int = 25, **period) -> dict:
        risks = self._analytics.stock_risks(self._period(**period))
        if status:
            risks = [r for r in risks if r.status == status.upper()]
        counts: dict[str, int] = {}
        for r in risks:
            counts[r.status] = counts.get(r.status, 0) + 1
        return {"total_en_riesgo": len(risks), "por_estado": counts,
                "referencias": [r.to_dict() for r in risks[:max(1, min(limit, 100))]]}

    def get_low_rotation_products(self, **period) -> list[dict]:
        return self._analytics.low_rotation_products(self._period(**period))

    def get_pending_purchase_orders(self) -> list[dict]:
        return self._analytics.pending_orders()

    def get_recurring_customers(self, limit: int = 10, **period) -> dict:
        return self._analytics.recurring_customers(self._period(**period), limit=limit)

    def search_products(self, text: str) -> list[dict]:
        if len(text.strip()) < 2:
            raise ValueError("El texto de búsqueda debe tener al menos 2 caracteres")
        return self._analytics.find_products(text)

    def get_latest_agent_reports(self, limit: int = 3) -> list[dict]:
        return [{"id": r.id, "agente": r.agent, "fecha": r.created_at.isoformat(), "modo": r.mode,
                 "resumen": r.summary[:3000]} for r in self._agent_runs.latest(limit=max(1, min(limit, 10)))]

    def create_purchase_order_draft(self, supplier_id: int, branch_id: int, items: list[dict], justification: str) -> dict:
        order = self._purchasing.create(
            PurchaseOrderCreate(supplier_id=supplier_id, branch_id=branch_id, items=items,
                                notes=f"[Propuesta IA - requiere aprobación humana] {justification}"[:500]),
            created_by="agente_inventario",
        )
        return {"order_id": order.id, "status": order.status.value, "supplier": order.supplier.name,
                "branch": order.branch.name, "total": float(order.total),
                "mensaje": "Orden creada en BORRADOR. Debe ser aprobada por una persona en el módulo de Compras."}

    # ------------------------------------------------------------------ registro
    def build(self) -> ToolRegistry:
        period_schema = _schema(PERIOD_PROPERTIES)
        registry = ToolRegistry()
        add = registry.register
        add(Tool("list_branches", "Lista las sucursales (id, nombre, ciudad).", _schema(), self.list_branches))
        add(Tool("get_kpis", "Devuelve los 8 KPI del dashboard (ventas, ticket, margen, agotamiento, baja rotación, "
                 "cumplimiento de pedidos, clientes recurrentes, rotación) con fórmula e interpretación.",
                 period_schema, self.get_kpis))
        add(Tool("get_sales_summary", "Resumen de ventas del periodo: número de ventas, ingresos, costo, margen y ticket promedio.",
                 period_schema, self.get_sales_summary))
        add(Tool("get_sales_by_branch", "Ventas, número de transacciones y ticket promedio por sucursal, ordenado de mayor a menor.",
                 period_schema, self.get_sales_by_branch))
        add(Tool("get_sales_by_category", "Unidades e ingresos por categoría de producto.", period_schema, self.get_sales_by_category))
        add(Tool("get_top_products", "Ranking de productos por unidades vendidas, ingresos o utilidad bruta. "
                 "ascending=true devuelve los de menor desempeño.",
                 _schema({**PERIOD_PROPERTIES,
                          "metric": {"type": "string", "enum": ["units_sold", "revenue", "gross_profit"]},
                          "limit": {"type": "integer", "minimum": 1, "maximum": 50},
                          "ascending": {"type": "boolean"}}), self.get_top_products))
        add(Tool("compare_periods", "Compara el periodo con el anterior de igual duración: crecimiento total, por sucursal "
                 "y productos con mayor alza o caída en unidades (tendencias).", period_schema, self.compare_periods))
        add(Tool("get_stock_risks", "Referencias producto-sucursal agotadas, bajo el mínimo o con pocos días de cobertura, "
                 "con demanda diaria, unidades en camino y cantidad sugerida de reposición, ordenadas por prioridad.",
                 _schema({**PERIOD_PROPERTIES,
                          "status": {"type": "string", "enum": ["AGOTADO", "BAJO_MINIMO", "RIESGO"]},
                          "limit": {"type": "integer", "minimum": 1, "maximum": 100}}), self.get_stock_risks))
        add(Tool("get_low_rotation_products", "Productos de baja rotación (vendidas / (vendidas + existencias) bajo el umbral).",
                 period_schema, self.get_low_rotation_products))
        add(Tool("get_pending_purchase_orders", "Órdenes de compra en BORRADOR o PENDIENTE agrupadas por proveedor, "
                 "indicando si están vencidas.", _schema(), self.get_pending_purchase_orders))
        add(Tool("get_recurring_customers", "Clientes identificados con más de una compra en el periodo (frecuentes).",
                 _schema({**PERIOD_PROPERTIES, "limit": {"type": "integer", "minimum": 1, "maximum": 50}}),
                 self.get_recurring_customers))
        add(Tool("search_products", "Busca productos por nombre o SKU y devuelve precio, proveedor y existencias por sucursal.",
                 _schema({"text": {"type": "string"}}, ["text"]), self.search_products))
        add(Tool("get_latest_agent_reports", "Últimos informes generados por los agentes de inventario y comercial.",
                 _schema({"limit": {"type": "integer", "minimum": 1, "maximum": 10}}), self.get_latest_agent_reports))
        add(Tool("create_purchase_order_draft", "Crea una orden de compra en estado BORRADOR (nunca la aprueba). "
                 "Todos los productos deben pertenecer al proveedor indicado.",
                 _schema({"supplier_id": {"type": "integer"}, "branch_id": {"type": "integer"},
                          "items": {"type": "array", "items": _schema(
                              {"product_id": {"type": "integer"}, "quantity": {"type": "integer", "minimum": 1}},
                              ["product_id", "quantity"])},
                          "justification": {"type": "string"}},
                         ["supplier_id", "branch_id", "items", "justification"]),
                 self.create_purchase_order_draft, writes_data=True))
        return registry


READ_ONLY_TOOLS = [
    "list_branches", "get_kpis", "get_sales_summary", "get_sales_by_branch", "get_sales_by_category",
    "get_top_products", "compare_periods", "get_stock_risks", "get_low_rotation_products",
    "get_pending_purchase_orders", "get_recurring_customers", "search_products", "get_latest_agent_reports",
]


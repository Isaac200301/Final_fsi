"""Endpoints del dashboard, reportes exportables y bitácora."""
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from backend.app.api.deps import get_analytics, get_audit, get_kpi_service, get_period, get_report_service
from backend.app.schemas.common import AuditLogRead, PeriodFilter
from backend.app.services.analytics import AnalyticsService
from backend.app.services.audit import AuditService
from backend.app.services.kpis import KpiService
from backend.app.services.reports import ReportService

router = APIRouter()

AI_DATA_USAGE = [
    "El chatbot consulta los KPI con la misma función (get_kpis) que alimenta estas tarjetas, por lo que sus cifras coinciden.",
    "El Analista comercial usa las ventas por sucursal, categoría y la comparación de periodos que se grafican aquí.",
    "El Analista de inventario usa el cálculo de riesgo de agotamiento que alimenta el KPI de Nivel de agotamiento.",
    "Cada respuesta de IA muestra qué funciones consultó, para poder contrastarla con este dashboard.",
]


@router.get("/dashboard", tags=["Dashboard"])
def dashboard(period: PeriodFilter = Depends(get_period), kpis: KpiService = Depends(get_kpi_service),
              analytics: AnalyticsService = Depends(get_analytics)):
    computed = kpis.compute(period)
    return {
        "period": {"start": period.start, "end": period.end, "branch_id": period.branch_id, "days": period.days},
        "kpis": [k.to_dict() for k in computed],
        "interpretation": kpis.interpretation(computed),
        "charts": {
            "sales_by_day": analytics.sales_by_day(period),
            "sales_by_branch": analytics.sales_by_branch(period),
            "sales_by_category": analytics.sales_by_category(period),
            "top_products": analytics.top_products(period, limit=8, metric="revenue"),
        },
        "ai_data_usage": AI_DATA_USAGE,
    }


@router.get("/reports/sales-by-product.csv", tags=["Reportes"])
def sales_report(period: PeriodFilter = Depends(get_period), reports: ReportService = Depends(get_report_service)):
    return _csv(reports.sales_by_product(period), f"ventas_por_producto_{period.start}_{period.end}.csv")


@router.get("/reports/replenishment.csv", tags=["Reportes"])
def replenishment_report(period: PeriodFilter = Depends(get_period), reports: ReportService = Depends(get_report_service)):
    return _csv(reports.replenishment(period), f"reposicion_{period.end}.csv")


@router.get("/audit-logs", response_model=list[AuditLogRead], tags=["Trazabilidad"])
def audit_logs(limit: int = Query(100, ge=1, le=500), audit: AuditService = Depends(get_audit)):
    return audit.latest(limit)


def _csv(content: str, filename: str) -> Response:
    return Response(content=content, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})

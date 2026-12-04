"""Generación de reportes exportables en CSV."""
import csv
import io

from backend.app.schemas.common import PeriodFilter
from backend.app.services.analytics import AnalyticsService


class ReportService:
    def __init__(self, analytics: AnalyticsService):
        self._analytics = analytics

    @staticmethod
    def _to_csv(headers: list[str], rows: list[list]) -> str:
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=";")
        writer.writerow(headers)
        writer.writerows(rows)
        return "﻿" + buffer.getvalue()  # BOM para que Excel reconozca UTF-8

    def sales_by_product(self, f: PeriodFilter) -> str:
        rows = [[p["sku"], p["product"], p["category"], p["units_sold"], p["revenue"], p["gross_profit"],
                 p["gross_margin_pct"], p["stock"]]
                for p in self._analytics.top_products(f, limit=50, metric="revenue")]
        headers = ["SKU", "Producto", "Categoría", "Unidades vendidas", "Ventas (COP)", "Utilidad bruta (COP)",
                   "Margen %", "Existencias"]
        return self._to_csv(headers, rows)

    def replenishment(self, f: PeriodFilter) -> str:
        rows = [[r.branch, r.sku, r.product, r.supplier, r.status, r.stock, r.min_stock, r.avg_daily_demand,
                 r.coverage_days if r.coverage_days is not None else "", r.incoming_units, r.recommended_qty]
                for r in self._analytics.stock_risks(f)]
        headers = ["Sucursal", "SKU", "Producto", "Proveedor", "Estado", "Existencias", "Mínimo",
                   "Demanda diaria", "Días de cobertura", "Unidades en camino", "Cantidad sugerida"]
        return self._to_csv(headers, rows)

"""Agente 2 – Analista comercial.

Responsabilidades: analizar ventas por producto, categoría y sucursal, identificar tendencias
frente al periodo anterior, sugerir acciones comerciales y presentar cifras contrastables con el dashboard.
Entrega al Analista de inventario la lista de productos con demanda en alza (handoff).
"""
from backend.app.ai.agents.base import AgentContext, Analysis, BaseAgent

SIGNIFICANT_GROWTH_PCT = 10.0


class CommercialAnalystAgent(BaseAgent):
    name = "analista_comercial"
    title = "Analista comercial"
    tool_names = ["list_branches", "get_kpis", "get_sales_summary", "get_sales_by_branch", "get_sales_by_category",
                  "get_top_products", "compare_periods", "get_low_rotation_products", "get_recurring_customers"]

    def role_description(self) -> str:
        return ("Tu responsabilidad es analizar las ventas por producto, categoría y sucursal, identificar tendencias "
                "frente al periodo anterior de igual duración y sugerir acciones comerciales concretas "
                "(promociones, combos, fidelización, exhibición). Las cifras deben coincidir con el dashboard.")

    def analyze(self, context: AgentContext) -> Analysis:
        args = self.period_args(context)
        comparison = self.call("compare_periods", **args)
        categories = self.call("get_sales_by_category", **args)
        top = self.call("get_top_products", metric="revenue", limit=5, **args)
        bottom = self.call("get_top_products", metric="units_sold", limit=5, ascending=True, **args)
        low_rotation = self.call("get_low_rotation_products", **args)
        customers = self.call("get_recurring_customers", limit=5, **args)

        growth = comparison["revenue_growth_pct"]
        branches = comparison["branches"]
        growing = [b for b in branches if (b["growth_pct"] or 0) >= SIGNIFICANT_GROWTH_PCT]
        falling = [b for b in branches if (b["growth_pct"] or 0) <= -SIGNIFICANT_GROWTH_PCT]
        low_rotation_ids = {p["product_id"] for p in low_rotation}
        # Un producto con exceso de inventario no se reporta como "en alza" aunque su venta crezca:
        # evita recomendar a la vez liquidarlo y reabastecerlo.
        rising = [p for p in comparison["rising_products"]
                  if p["growth_pct"] >= SIGNIFICANT_GROWTH_PCT and p["product_id"] not in low_rotation_ids]
        falling_products = [p for p in comparison["falling_products"] if p["growth_pct"] <= -SIGNIFICANT_GROWTH_PCT]

        recommendations = []
        for b in falling:
            recommendations.append(f"Activar promociones de tráfico y revisar surtido en {b['branch']} "
                                   f"(ventas {b['growth_pct']}% vs periodo anterior) (requiere validación humana)")
        for b in growing:
            recommendations.append(f"Asegurar abastecimiento y personal en {b['branch']}, que crece {b['growth_pct']}% "
                                   "(requiere validación humana)")
        if rising:
            recommendations.append("Garantizar existencias de productos en alza: " + ", ".join(p["product"] for p in rising)
                                   + " (se envían al Analista de inventario) (requiere validación humana)")
        if low_rotation:
            recommendations.append("Liquidar o combinar en combos los productos de baja rotación: "
                                   + ", ".join(p["product"] for p in low_rotation[:5]) + " (requiere validación humana)")
        if falling_products:
            recommendations.append("Revisar precio/exhibición de productos en caída: "
                                   + ", ".join(p["product"] for p in falling_products) + " (requiere validación humana)")
        if customers["recurring_customers"]:
            recommendations.append(f"Crear beneficios de fidelización para los {customers['recurring_customers']} clientes "
                                   "recurrentes (requiere validación humana)")

        findings = {
            "periodo_actual": comparison["current_period"], "periodo_anterior": comparison["previous_period"],
            "crecimiento_ventas_pct": growth, "sucursales": branches, "categorias": categories,
            "top_productos_ingresos": top, "productos_menor_venta": bottom,
            "productos_en_alza": rising, "productos_en_caida": falling_products,
            "baja_rotacion": low_rotation, "clientes": customers,
        }
        handoff = {"rising_products": [{"product_id": p["product_id"], "product": p["product"], "growth_pct": p["growth_pct"]}
                                       for p in rising],
                   "falling_branches": [b["branch"] for b in falling]}
        return Analysis(findings=findings, recommendations=recommendations, handoff=handoff,
                        summary=self._summary(comparison, categories, top, rising, falling_products, low_rotation, growing, falling))

    @staticmethod
    def _summary(comparison, categories, top, rising, falling_products, low_rotation, growing, falling) -> str:
        cur, prev = comparison["current_period"], comparison["previous_period"]
        growth = comparison["revenue_growth_pct"]
        lines = ["## Informe del Analista comercial",
                 f"Periodo: {cur['start']} a {cur['end']} (comparado con {prev['start']} a {prev['end']}).", "",
                 f"- Ventas: **{cur['revenue']:,.0f} COP** en {cur['sales_count']} transacciones "
                 f"(ticket promedio {cur['avg_ticket']:,.0f} COP, margen {cur['gross_margin_pct']}%).",
                 f"- Variación frente al periodo anterior: **{growth if growth is not None else 'sin datos'}%**."]
        if categories:
            lines.append(f"- Categoría líder: {categories[0]['category']} ({categories[0]['revenue']:,.0f} COP).")
        if top:
            lines.append("- Productos con más ingresos: " + ", ".join(f"{p['product']} ({p['revenue']:,.0f})" for p in top[:3]) + ".")
        lines += ["", "### Tendencias"]
        for b in comparison["branches"]:
            g = b["growth_pct"]
            lines.append(f"- {b['branch']}: {b['revenue']:,.0f} COP ({'+' if g and g > 0 else ''}{g if g is not None else 'n/d'}%).")
        if rising:
            lines.append("- En alza: " + ", ".join(f"{p['product']} (+{p['growth_pct']}%)" for p in rising) + ".")
        if falling_products:
            lines.append("- En caída: " + ", ".join(f"{p['product']} ({p['growth_pct']}%)" for p in falling_products) + ".")
        if low_rotation:
            lines.append(f"- {len(low_rotation)} productos de baja rotación: " + ", ".join(p["product"] for p in low_rotation[:5]) + ".")
        lines += ["", "### Acciones sugeridas (requieren validación humana)"]
        if falling:
            lines.append("- Promociones focalizadas en: " + ", ".join(b["branch"] for b in falling) + ".")
        if growing:
            lines.append("- Reforzar abastecimiento en: " + ", ".join(b["branch"] for b in growing) + ".")
        if low_rotation:
            lines.append("- Combos o descuentos para liberar inventario de baja rotación.")
        lines.append("- Contrastar estas cifras con las tarjetas de Ventas totales, Ticket promedio y Margen bruto del dashboard.")
        return "\n".join(lines)

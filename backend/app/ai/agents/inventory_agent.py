"""Agente 1 – Analista de inventario.

Responsabilidades: consultar existencias, identificar referencias bajo el mínimo o en riesgo,
generar recomendaciones de reposición agrupadas por proveedor y explicar sus criterios.
Puede (solo si el usuario lo autoriza) crear órdenes de compra en BORRADOR, nunca aprobarlas.
"""
from collections import defaultdict

from backend.app.ai.agents.base import AgentContext, Analysis, BaseAgent
from backend.app.services.analytics import SEVERITY

CRITERIA = [
    "1. Severidad: AGOTADO (sin existencias) > BAJO_MINIMO (existencias < mínimo) > RIESGO (cobertura < días objetivo).",
    "2. Dentro de cada nivel, mayor prioridad a mayor impacto = demanda diaria × margen unitario (utilidad que se deja de ganar).",
    "3. Productos con demanda en alza reportados por el Analista comercial reciben un aumento de prioridad y de cantidad.",
    "4. Cantidad sugerida = demanda diaria × (tiempo de entrega del proveedor + días de cobertura objetivo) + mínimo "
    "− existencias − unidades ya pedidas (órdenes en BORRADOR o PENDIENTE).",
]
RISING_DEMAND_BOOST = 0.2  # +20 % de cantidad para productos en tendencia creciente


def _products(count: int) -> str:
    return f"{count} producto" if count == 1 else f"{count} productos"


class InventoryAnalystAgent(BaseAgent):
    name = "analista_inventario"
    title = "Analista de inventario"
    tool_names = ["list_branches", "get_stock_risks", "get_pending_purchase_orders", "search_products",
                  "get_low_rotation_products"]
    write_tool_names = ["create_purchase_order_draft"]

    def role_description(self) -> str:
        return ("Tu responsabilidad es evitar agotamientos: revisar existencias, detectar referencias bajo el mínimo "
                "o en riesgo, proponer reposiciones priorizadas agrupadas por proveedor y explicar los criterios.\n"
                "Criterios de priorización:\n" + "\n".join(CRITERIA) +
                "\nNunca apruebes órdenes de compra; como máximo puedes crear borradores si la herramienta está disponible.")

    def analyze(self, context: AgentContext) -> Analysis:
        args = self.period_args(context)
        risks = self.call("get_stock_risks", limit=100, **args)["referencias"]
        pending = self.call("get_pending_purchase_orders")
        rising = {p["product_id"]: p["growth_pct"] for p in context.handoff.get("rising_products", [])}

        for risk in risks:
            if risk["product_id"] in rising and risk["recommended_qty"] > 0:
                risk["recommended_qty"] = round(risk["recommended_qty"] * (1 + RISING_DEMAND_BOOST))
                risk["priority_score"] = round(risk["priority_score"] * (1 + RISING_DEMAND_BOOST), 2)
                risk["tendencia_alza_pct"] = rising[risk["product_id"]]
        # La severidad manda (criterio 1); el ajuste por tendencia solo reordena dentro del mismo nivel.
        risks.sort(key=lambda r: (SEVERITY[r["status"]], r["priority_score"]), reverse=True)

        proposals = self._group_by_supplier(risks)
        counts = defaultdict(int)
        for r in risks:
            counts[r["status"]] += 1
        covered = [r for r in risks if r["recommended_qty"] == 0 and r["incoming_units"] > 0]
        overdue = [o for s in pending for o in s["orders"] if o["overdue"]]

        recommendations = [
            f"Reponer {p['total_units']} unidades con {p['supplier']} para {p['branch']} "
            f"({_products(len(p['items']))}, ≈ {p['estimated_cost']:,.0f} COP) (requiere validación humana)"
            for p in proposals[:8]
        ]
        if overdue:
            recommendations.append(f"Hacer seguimiento a {len(overdue)} órdenes PENDIENTES vencidas con los proveedores "
                                   "(requiere validación humana)")

        created = []
        if context.allow_writes:
            for p in proposals[:3]:
                created.append(self.call("create_purchase_order_draft", supplier_id=p["supplier_id"], branch_id=p["branch_id"],
                                         items=[{"product_id": i["product_id"], "quantity": i["quantity"]} for i in p["items"]],
                                         justification=f"Reposición sugerida por el analista de inventario: {len(p['items'])} referencias en riesgo"))

        findings = {
            "referencias_en_riesgo": len(risks), "por_estado": dict(counts),
            "prioridades": risks[:15], "propuestas_por_proveedor": proposals,
            "cubiertas_por_ordenes_en_camino": [f"{r['product']} ({r['branch']})" for r in covered],
            "ordenes_vencidas": overdue, "criterios": CRITERIA, "borradores_creados": created,
            "productos_con_tendencia_alza_considerados": list(rising),
        }
        return Analysis(findings=findings, recommendations=recommendations,
                        summary=self._summary(context, risks, counts, proposals, overdue, created, rising))

    @staticmethod
    def _group_by_supplier(risks: list[dict]) -> list[dict]:
        groups: dict[tuple[int, int], dict] = {}
        for r in risks:
            if r["recommended_qty"] <= 0:
                continue
            g = groups.setdefault((r["supplier_id"], r["branch_id"]), {
                "supplier_id": r["supplier_id"], "supplier": r["supplier"], "branch_id": r["branch_id"],
                "branch": r["branch"], "items": [], "total_units": 0, "estimated_cost": 0.0, "priority": (0, 0.0),
            })
            g["items"].append({"product_id": r["product_id"], "product": r["product"], "quantity": r["recommended_qty"],
                               "status": r["status"]})
            g["total_units"] += r["recommended_qty"]
            g["estimated_cost"] += r["recommended_qty"] * r["unit_cost"]
            g["priority"] = max(g["priority"], (SEVERITY[r["status"]], r["priority_score"]))
        proposals = sorted(groups.values(), key=lambda g: g["priority"], reverse=True)
        for proposal in proposals:
            del proposal["priority"]
        return proposals

    @staticmethod
    def _summary(context, risks, counts, proposals, overdue, created, rising) -> str:
        lines = [f"## Informe del Analista de inventario",
                 f"Periodo de demanda analizado: {context.period.start} a {context.period.end}.", ""]
        if not risks:
            lines.append("No se encontraron referencias agotadas, bajo el mínimo ni en riesgo. No se requiere reposición.")
            return "\n".join(lines)
        lines.append(f"Se identificaron **{len(risks)} referencias en riesgo**: "
                     + ", ".join(f"{v} {k}" for k, v in counts.items()) + ".")
        lines += ["", "### Prioridades principales"]
        for r in risks[:5]:
            cov = f"{r['coverage_days']} días de cobertura" if r["coverage_days"] is not None else "sin ventas recientes"
            trend = f", demanda en alza {r['tendencia_alza_pct']}%" if "tendencia_alza_pct" in r else ""
            lines.append(f"- **{r['product']}** en {r['branch']}: {r['status']}, existencias {r['stock']} "
                         f"(mínimo {r['min_stock']}), {cov}{trend}. Sugerido: {r['recommended_qty']} und.")
        if proposals:
            lines += ["", "### Reposición sugerida por proveedor"]
            for p in proposals[:5]:
                lines.append(f"- {p['supplier']} → {p['branch']}: {p['total_units']} unidades en {_products(len(p['items']))} "
                             "(requiere validación humana).")
        if rising:
            lines.append(f"\nSe aplicó un ajuste de +{int(RISING_DEMAND_BOOST * 100)}% a {len(rising)} productos con demanda "
                         "en alza informados por el Analista comercial.")
        if overdue:
            lines.append(f"\n⚠ Hay {len(overdue)} órdenes pendientes vencidas que deben gestionarse con los proveedores.")
        if created:
            lines.append(f"\nSe crearon {len(created)} órdenes en BORRADOR (ids "
                         + ", ".join(str(c["order_id"]) for c in created) + ") que esperan aprobación en Compras.")
        lines += ["", "### Criterios utilizados", *CRITERIA]
        return "\n".join(lines)

"""Enrutador de intenciones para el modo determinista del chatbot (sin modelo de lenguaje).

Cada intención define palabras clave, la herramienta de negocio que consulta y cómo redactar
la respuesta. Si ninguna intención coincide, el chatbot declara que no tiene información suficiente.
"""
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

from backend.app.core.text import normalize


def cop(value: float) -> str:
    return f"{value:,.0f} COP".replace(",", ".")


@dataclass(frozen=True)
class Intent:
    name: str
    patterns: tuple[str, ...]
    tool: str
    build_args: Callable[[str, dict], dict]
    format: Callable[[object], str]

    def score(self, text: str) -> int:
        return sum(1 for p in self.patterns if re.search(p, text))


def period_args(text: str, today: date) -> dict:
    if "hoy" in text:
        return {"start": today.isoformat(), "end": today.isoformat()}
    if "semana" in text or "7 dias" in text:
        return {"start": (today - timedelta(days=6)).isoformat(), "end": today.isoformat()}
    if "trimestre" in text or "90 dias" in text:
        return {"start": (today - timedelta(days=89)).isoformat(), "end": today.isoformat()}
    return {"start": (today - timedelta(days=29)).isoformat(), "end": today.isoformat()}


# ---------------------------------------------------------------------- formateadores
def _fmt_top(rows) -> str:
    lines = ["Productos con mayor volumen de ventas (unidades) en el periodo:"]
    lines += [f"{i}. {r['product']}: {r['units_sold']} und · {cop(r['revenue'])}" for i, r in enumerate(rows, 1)]
    return "\n".join(lines)


def _fmt_bottom(rows) -> str:
    lines = ["Productos con menor volumen de ventas en el periodo:"]
    lines += [f"{i}. {r['product']}: {r['units_sold']} und · existencias {r['stock']}" for i, r in enumerate(rows, 1)]
    return "\n".join(lines)


def _fmt_risks(data) -> str:
    if not data["total_en_riesgo"]:
        return "No hay productos con riesgo de agotamiento en este momento."
    states = ", ".join(f"{v} {k}" for k, v in data["por_estado"].items())
    lines = [f"Hay {data['total_en_riesgo']} referencias con riesgo de agotamiento ({states}). Las más prioritarias:"]
    for r in data["referencias"][:8]:
        lines.append(f"- {r['product']} en {r['branch']}: {r['status']}, existencias {r['stock']} (mínimo {r['min_stock']}), "
                     f"sugerido reponer {r['recommended_qty']} und")
    return "\n".join(lines)


def _fmt_branches(rows, lowest: bool) -> str:
    if not rows:
        return "No hay ventas registradas en el periodo."
    ordered = sorted(rows, key=lambda r: r["revenue"], reverse=not lowest)
    best = ordered[0]
    label = "menor" if lowest else "mayor"
    lines = [f"La sucursal con {label} nivel de ventas es {best['branch']} con {cop(best['revenue'])} "
             f"({best['sales_count']} ventas). Ranking completo:"]
    lines += [f"- {r['branch']}: {cop(r['revenue'])}" for r in ordered]
    return "\n".join(lines)


def _fmt_pending(groups) -> str:
    if not groups:
        return "No hay proveedores con pedidos pendientes."
    lines = ["Proveedores con pedidos pendientes:"]
    for g in groups:
        detail = ", ".join(f"#{o['order_id']} {o['status']} para {o['branch']} (entrega {o['expected_date']}"
                           f"{', VENCIDA' if o['overdue'] else ''})" for o in g["orders"])
        lines.append(f"- {g['supplier']}: {detail}")
    return "\n".join(lines)


def _fmt_kpis(data) -> str:
    p = data["periodo"]
    lines = [f"Indicadores del {p['start']} al {p['end']}:"]
    for k in data["kpis"]:
        value = cop(k["valor"]) if k["unidad"] == "COP" else f"{k['valor']} {k['unidad']}"
        lines.append(f"- {k['nombre']}: {value}")
    lines += ["", "Interpretación:"] + [f"- {n}" for n in data["interpretacion"]]
    return "\n".join(lines)


def _fmt_customers(data) -> str:
    if not data["recurring_customers"]:
        return "No hay clientes con más de una compra en el periodo."
    lines = [f"{data['recurring_customers']} de {data['identified_customers']} clientes identificados compraron más de una vez "
             f"({data['recurring_rate_pct']}%). Los de mayor actividad:"]
    lines += [f"- {c['customer']}: {c['purchases']} compras · {cop(c['total_spent'])}" for c in data["top_customers"]]
    return "\n".join(lines)


def _fmt_low_rotation(rows) -> str:
    if not rows:
        return "No hay productos de baja rotación en el periodo."
    lines = ["Productos de baja rotación (vendidas / (vendidas + existencias) bajo el umbral):"]
    lines += [f"- {r['product']}: {r['units_sold']} vendidas, {r['stock']} en existencias (proporción {r['sell_through']})" for r in rows]
    return "\n".join(lines)


def _fmt_categories(rows) -> str:
    if not rows:
        return "No hay ventas registradas en el periodo."
    return "Ventas por categoría:\n" + "\n".join(f"- {r['category']}: {cop(r['revenue'])} ({r['units']} und)" for r in rows)


def _fmt_trends(data) -> str:
    growth = data["revenue_growth_pct"]
    lines = [f"Ventas del periodo: {cop(data['current_period']['revenue'])}; periodo anterior: "
             f"{cop(data['previous_period']['revenue'])} (variación {growth if growth is not None else 'n/d'}%)."]
    lines += [f"- {b['branch']}: {b['growth_pct'] if b['growth_pct'] is not None else 'n/d'}%" for b in data["branches"]]
    if data["rising_products"]:
        lines.append("En alza: " + ", ".join(f"{p['product']} (+{p['growth_pct']}%)" for p in data["rising_products"]))
    return "\n".join(lines)


def _fmt_products(rows) -> str:
    if not rows:
        return "No encontré productos con ese nombre en el catálogo."
    lines = []
    for p in rows[:5]:
        branches = ", ".join(f"{b}: {q}" for b, q in p["stock_by_branch"].items())
        lines.append(f"- {p['product']} ({p['sku']}): precio {cop(p['unit_price'])}, existencias totales {p['total_stock']} "
                     f"[{branches}], proveedor {p['supplier']}")
    return "\n".join(lines)


def _fmt_agents(rows) -> str:
    if not rows:
        return "Aún no hay informes de agentes. Ejecútelos desde el módulo Agentes IA."
    return "\n\n".join(f"**{r['agente']}** ({r['fecha']}, modo {r['modo']}):\n{r['resumen'][:800]}" for r in rows[:2])


HELP_TEXT = ("Puedo responder preguntas sobre: productos más y menos vendidos, riesgo de agotamiento, ventas por sucursal "
             "y categoría, tendencias frente al periodo anterior, proveedores con pedidos pendientes, KPI del dashboard, "
             "clientes frecuentes, productos de baja rotación, precio y existencias de un producto, e informes de los agentes.")


def _product_term(text: str) -> str:
    match = re.search(r"(?:precio|existencias|stock|cuesta|cuanto vale|inventario)\s+(?:de la |del |de |tiene |hay de )?(?:el |la |los |las )?([a-z0-9 ]{3,40})", text)
    term = match.group(1) if match else text
    return re.sub(r"\b(en|hay|tiene|actual)\b.*$", "", term).strip(" ?¿.")


def build_intents(period: Callable[[str], dict], branch: Callable[[str], dict]) -> list[Intent]:
    with_period = lambda text, _ctx: {**period(text), **branch(text)}  # noqa: E731
    return [
        Intent("productos_menos_vendidos", (r"menos vendid", r"menor (volumen de )?venta", r"peor(es)? producto"),
               "get_top_products", lambda t, c: {**with_period(t, c), "ascending": True, "limit": 5}, _fmt_bottom),
        Intent("productos_mas_vendidos", (r"mas vendid", r"mayor volumen", r"\btop\b", r"producto.*(estrella|mas venta)"),
               "get_top_products", lambda t, c: {**with_period(t, c), "limit": 5}, _fmt_top),
        Intent("riesgo_agotamiento", (r"agot", r"riesgo", r"reponer|reposicion", r"bajo (el )?minimo"),
               "get_stock_risks", lambda t, c: {**with_period(t, c), "limit": 10}, _fmt_risks),
        Intent("sucursal_menor_venta", (r"sucursal.*(menor|menos|peor|baj)", r"(menor|menos|peor).*sucursal"),
               "get_sales_by_branch", lambda t, c: period(t), lambda rows: _fmt_branches(rows, lowest=True)),
        Intent("sucursal_mayor_venta", (r"sucursal.*(mayor|mas|mejor)", r"(mayor|mejor).*sucursal", r"ventas por sucursal"),
               "get_sales_by_branch", lambda t, c: period(t), lambda rows: _fmt_branches(rows, lowest=False)),
        Intent("pedidos_pendientes", (r"proveedor", r"pedido", r"orden(es)? de compra", r"pendiente"),
               "get_pending_purchase_orders", lambda t, c: {}, _fmt_pending),
        Intent("baja_rotacion", (r"baja rotacion", r"no se vende", r"exceso de inventario"),
               "get_low_rotation_products", with_period, _fmt_low_rotation),
        Intent("clientes_frecuentes", (r"cliente", r"frecuente", r"recurrente", r"fidel"),
               "get_recurring_customers", lambda t, c: {**with_period(t, c), "limit": 5}, _fmt_customers),
        Intent("categorias", (r"categoria",), "get_sales_by_category", with_period, _fmt_categories),
        Intent("tendencias", (r"tendencia", r"crec", r"compar", r"periodo anterior"), "compare_periods", with_period, _fmt_trends),
        Intent("kpis", (r"\bkpi", r"indicador", r"ventas totales", r"ticket", r"margen", r"resumen", r"dashboard", r"cuanto (se )?vend"),
               "get_kpis", with_period, _fmt_kpis),
        Intent("producto", (r"precio", r"cuesta", r"existencias de", r"stock de", r"cuanto vale"),
               "search_products", lambda t, c: {"text": _product_term(t)}, _fmt_products),
        Intent("informes_agentes", (r"agente", r"informe"), "get_latest_agent_reports", lambda t, c: {"limit": 2}, _fmt_agents),
    ]

"""Genera el informe técnico y funcional (HTML y PDF) con cifras reales de la base de datos.

Uso:  python tools/build_report.py --repo-url https://github.com/usuario/repositorio [--author "Nombre"]
Requiere haber generado las capturas (tools/capture_evidence.py) y tener Playwright con Chromium para el PDF.
"""
import argparse
import html
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.core.database import SessionLocal  # noqa: E402
from backend.app.schemas.common import PeriodFilter  # noqa: E402
from backend.app.services.analytics import AnalyticsService  # noqa: E402
from backend.app.services.kpis import KpiService  # noqa: E402

OUT_DIR = ROOT / "informe"
TEMPLATE = Path(__file__).with_name("report_template.html")
SHOTS = "../docs/capturas"
TALL = {"08_dashboard_filtrado_sucursal"}  # capturas de página completa

EVIDENCE = [
    ("01_dashboard_general", "Pantalla principal: dashboard general",
     "Ocho tarjetas KPI calculadas desde la base de datos, cuatro gráficos, filtros por periodo y sucursal, exportación CSV, "
     "interpretación automática y explicación de cómo la IA usa estos datos."),
    ("02_gestion_productos", "Módulo de gestión de información (productos)",
     "Listado con búsqueda y filtro por categoría, margen calculado y acciones de edición y eliminación (CRUD)."),
    ("03a_validacion_precio_menor_costo", "Validación al crear un registro",
     "Al intentar crear un producto con precio menor que el costo, el servidor rechaza la operación y el formulario muestra el mensaje."),
    ("03b_formulario_actualizacion", "Formulario de actualización de registros",
     "Edición de un producto existente (inventario mínimo, precio, proveedor, estado)."),
    ("04a_flujo_venta_registrada", "Proceso de negocio completo: registro de venta",
     "Venta con dos productos para un cliente: el sistema valida existencias, descuenta inventario, calcula la utilidad y deja traza. "
     "La venta nueva aparece primera en el historial."),
    ("04b_validacion_existencias_insuficientes", "Manejo de errores en el flujo de venta",
     "Al solicitar 999 unidades la venta se rechaza indicando las existencias disponibles; el inventario no cambia (transacción atómica)."),
    ("04c_ordenes_compra_borrador", "Flujo de abastecimiento: orden en borrador",
     "Orden de compra pendiente de aprobación humana."),
    ("04d_orden_recibida_actualiza_inventario", "Flujo de abastecimiento: orden aprobada y recibida",
     "Tras aprobar y recibir la orden, el estado pasa a RECIBIDA, las existencias aumentan y se mide si la entrega fue a tiempo."),
    ("05a_chatbot_consultas", "Chatbot respondiendo consultas pertinentes",
     "Preguntas sobre riesgo de agotamiento y sucursal con menor venta. Cada respuesta indica que es generada por IA y qué funciones consultó."),
    ("05b_chatbot_sin_informacion", "Chatbot ante una pregunta sin respuesta disponible",
     "Ante una pregunta ajena al negocio, el chatbot declara que no tiene información suficiente y explica qué puede responder."),
    ("06_agente_inventario", "Primer agente: Analista de inventario",
     "Prioriza referencias por severidad e impacto, propone reposición por proveedor con costo estimado, alerta órdenes vencidas y explica sus criterios."),
    ("07_agente_comercial", "Segundo agente: Analista comercial",
     "Compara con el periodo anterior, identifica tendencias por sucursal y producto, productos de baja rotación y sugiere acciones."),
    ("07b_interaccion_agentes", "Interacción entre los dos agentes",
     "Ejecución coordinada: el Analista comercial entrega los productos en alza al Analista de inventario, que ajusta prioridad y cantidades."),
    ("08_dashboard_filtrado_sucursal", "Dashboard con KPI y gráficos filtrados por sucursal",
     "Los mismos indicadores recalculados para una sola sucursal: se obtienen de consultas, no de valores fijos."),
    ("08b_inventario_alertas", "Inventario con alertas",
     "Existencias por sucursal filtradas a referencias agotadas o bajo el mínimo, con opción de ajuste por conteo físico."),
    ("09_bitacora_trazabilidad", "Bitácora de operaciones (trazabilidad)",
     "Operaciones realizadas durante la demostración: productos, ventas y cambios de estado de órdenes."),
]


def esc(text) -> str:
    return html.escape(str(text))


def cop(value: float) -> str:
    return f"$ {value:,.0f}".replace(",", ".")


def pct(value: float | None, signed: bool = False) -> str:
    if value is None:
        return "n/d"
    return (f"{value:+.1f} %" if signed else f"{value:.2f} %").replace(".", ",")


def kpi_value(kpi) -> str:
    if kpi.unit == "COP":
        return cop(kpi.value)
    if kpi.unit == "%":
        return pct(kpi.value)
    return f"{kpi.value:g} {kpi.unit}".replace(".", ",")


def run_tests() -> tuple[str, dict[str, int]]:
    result = subprocess.run([sys.executable, "-m", "pytest", "-p", "no:warnings", "-rA"], cwd=ROOT,
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    summary = re.findall(r"(\d+ passed[^\n=]*)", result.stdout)
    by_file: dict[str, int] = {}
    for name in re.findall(r"^PASSED (\S+)", result.stdout, flags=re.M):
        file = name.split("::")[0].replace("\\", "/").split("/")[-1]
        by_file[file] = by_file.get(file, 0) + 1
    return (summary[-1].strip() if summary else "sin resultado"), by_file


def rows(items: list[list[str]]) -> str:
    return "".join("<tr>" + "".join(items_row) + "</tr>" for items_row in items)


def build_context(author: str, repo_url: str, date_text: str) -> dict[str, str]:
    session = SessionLocal()
    analytics = AnalyticsService(session)
    period = PeriodFilter()
    kpi_service = KpiService(analytics)
    kpis = kpi_service.compute(period)
    by_key = {k.key: k for k in kpis}
    comparison = analytics.period_comparison(period)
    test_summary, tests_by_file = run_tests()
    fulfillment = by_key["cumplimiento_pedidos"].detail
    stockout = by_key["nivel_agotamiento"].detail
    turnover = by_key["rotacion_inventario"]
    branches = comparison["branches"]
    lowest = min(branches, key=lambda b: b["revenue"])
    best = max(branches, key=lambda b: b["growth_pct"] if b["growth_pct"] is not None else -1e9)

    kpi_rows = rows([[f"<td><strong>{esc(k.name)}</strong></td>", f"<td>{esc(k.definition)}</td>", f"<td>{esc(k.formula)}</td>",
                      f"<td>{esc(k.source)}</td>", f"<td class='num'>{esc(kpi_value(k))}</td>"] for k in kpis])
    branch_rows = rows([[f"<td>{esc(b['branch'])}</td>", f"<td class='num'>{cop(b['revenue'])}</td>",
                         f"<td class='num'>{cop(b['previous_revenue'])}</td>", f"<td class='num'>{pct(b['growth_pct'], True)}</td>"]
                        for b in branches])
    evidence = "".join(
        f"<figure class='{'tall' if name in TALL else ''}'><figcaption><strong>Figura {i}. {esc(title)}.</strong> {esc(desc)}</figcaption>"
        f"<img src='{SHOTS}/{name}.png' alt='{esc(title)}'></figure>" for i, (name, title, desc) in enumerate(EVIDENCE, 1))
    tests_rows = rows([[f"<td><code>{esc(f)}</code></td>", f"<td class='num'>{n}</td>"] for f, n in sorted(tests_by_file.items())])
    kpi_analysis = (
        f"La sucursal con menor venta es <strong>{esc(lowest['branch'])}</strong> y la de mayor crecimiento es "
        f"<strong>{esc(best['branch'])}</strong> ({pct(best['growth_pct'], True)}). El agotamiento afecta "
        f"{stockout['agotadas']} de {stockout['referencias']} referencias producto-sucursal. De las {fulfillment['due_orders']} "
        f"órdenes que debían entregarse, {fulfillment['on_time']} llegaron a tiempo, {fulfillment['late']} tarde y "
        f"{fulfillment['not_delivered']} siguen pendientes. Una rotación de {str(turnover.value).replace('.', ',')} veces en 30 días "
        f"indica que el inventario promedio ({cop(turnover.detail['avg_inventory_value'])}) se vende aproximadamente una vez al mes."
    )
    return {
        "AUTHOR": esc(author), "REPO_URL": esc(repo_url), "DATE": esc(date_text),
        "PERIOD_START": esc(period.start), "PERIOD_END": esc(period.end),
        "SALES": cop(by_key["ventas_totales"].value), "GROWTH": pct(comparison["revenue_growth_pct"], True),
        "MARGIN": pct(by_key["margen_bruto"].value), "STOCKOUT": pct(by_key["nivel_agotamiento"].value),
        "FULFILLMENT": pct(fulfillment["fulfillment_pct"]), "TEST_SUMMARY": esc(test_summary),
        "TEST_COUNT": test_summary.split(" ")[0], "KPI_ROWS": kpi_rows,
        "KPI_NOTES": "".join(f"<li>{esc(n)}</li>" for n in kpi_service.interpretation(kpis)),
        "BRANCH_ROWS": branch_rows, "KPI_ANALYSIS": kpi_analysis, "EVIDENCE": evidence, "TEST_ROWS": tests_rows,
    }


def render(context: dict[str, str]) -> str:
    text = TEMPLATE.read_text(encoding="utf-8")
    for key, value in context.items():
        text = text.replace("{{" + key + "}}", value)
    missing = re.findall(r"\{\{[A-Z_]+\}\}", text)
    if missing:
        raise ValueError(f"Marcadores sin reemplazar: {missing}")
    return text


def export_pdf(html_path: Path) -> Path:
    from playwright.sync_api import sync_playwright

    pdf_path = html_path.with_suffix(".pdf")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(html_path.as_uri())
        page.wait_for_function("document.querySelectorAll('.mermaid svg').length === 2", timeout=30000)
        page.pdf(path=str(pdf_path), format="Letter", print_background=True, display_header_footer=True,
                 header_template="<span></span>",
                 footer_template="<div style='font-size:8px;width:100%;text-align:center;color:#666'>MercaRío ERP — "
                                 "página <span class='pageNumber'></span> de <span class='totalPages'></span></div>",
                 margin={"top": "2cm", "bottom": "2cm", "left": "2cm", "right": "2cm"})
        browser.close()
    return pdf_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-url", default="(pendiente: URL del repositorio GitHub)")
    parser.add_argument("--author", default="Isaac Cano Orozco")
    parser.add_argument("--date", default="4 de diciembre de 2026")
    parser.add_argument("--no-pdf", action="store_true")
    args = parser.parse_args()
    OUT_DIR.mkdir(exist_ok=True)
    html_path = OUT_DIR / "Informe_Trabajo_Final_FSI.html"
    html_path.write_text(render(build_context(args.author, args.repo_url, args.date)), encoding="utf-8")
    print("HTML:", html_path)
    if not args.no_pdf:
        print("PDF:", export_pdf(html_path))


if __name__ == "__main__":
    main()

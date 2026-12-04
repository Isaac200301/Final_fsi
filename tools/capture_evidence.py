"""Genera las capturas de evidencia recorriendo la aplicación en un navegador real (Playwright).

Requisitos: la aplicación en ejecución (uvicorn) y `pip install playwright && playwright install chromium`.
Uso:  python -m backend.seed --reset   (el recorrido crea el producto LAC-010, así que parte de datos limpios)
      python tools/capture_evidence.py [--url http://127.0.0.1:8000]
Las imágenes se guardan en docs/capturas/.
"""
import argparse
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

OUT = Path(__file__).resolve().parents[1] / "docs" / "capturas"


def shot(page: Page, name: str, full: bool = False) -> None:
    page.wait_for_timeout(700)
    page.screenshot(path=OUT / f"{name}.png", full_page=full)
    print("captura:", name)


def submit_modal(page: Page) -> None:
    page.click("#modal-form button[type=submit]")
    page.wait_for_selector("#modal", state="hidden")
    page.wait_for_timeout(400)


def go(page: Page, base: str, route: str) -> None:
    page.goto(f"{base}/#/{route}")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(1200)


def ask_chatbot(page: Page, question: str) -> None:
    """Envía la pregunta y espera a que el botón se reactive (respuesta completa, LLM o determinista)."""
    page.fill("#chat-input", question)
    page.click("#chat-form button")
    page.wait_for_selector("#chat-form button:disabled", state="detached", timeout=180000)
    page.wait_for_timeout(500)

def run(base: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page.on("dialog", lambda d: d.accept())

        go(page, base, "dashboard")
        shot(page, "01_dashboard_general")

        go(page, base, "productos")
        shot(page, "02_gestion_productos")
        page.click("#p-new")
        page.fill("[name=sku]", "LAC-010")
        page.fill("[name=name]", "Leche deslactosada 1 L")
        page.select_option("[name=category_id]", label="Lácteos")
        page.select_option("[name=supplier_id]", label="Lácteos del Valle S.A.S.")
        page.fill("[name=unit_cost]", "3600")
        page.fill("[name=unit_price]", "3000")
        page.click("#modal-form button[type=submit]")
        shot(page, "03a_validacion_precio_menor_costo")
        page.fill("[name=unit_price]", "4900")
        submit_modal(page)
        page.fill("#p-text", "deslactosada")
        page.wait_for_timeout(800)
        page.click("[data-edit]")
        page.fill("[name=min_stock]", "25")
        shot(page, "03b_formulario_actualizacion")
        submit_modal(page)

        go(page, base, "ventas")
        page.select_option("[name=branch]", index=1)
        page.select_option("[name=customer]", index=3)
        page.select_option("#lines [name=product]", index=1)
        page.fill("#lines [name=qty]", "3")
        page.click("#add-line")
        page.locator("#lines .line").nth(1).locator("[name=product]").select_option(index=6)
        page.click("#sale-form button[type=submit]")
        shot(page, "04a_flujo_venta_registrada")
        page.locator("#lines [name=product]").first.select_option(index=1)
        page.fill("#lines [name=qty]", "999")
        page.click("#sale-form button[type=submit]")
        shot(page, "04b_validacion_existencias_insuficientes")

        go(page, base, "compras")
        page.select_option("#po-status", "BORRADOR")
        page.wait_for_timeout(800)
        shot(page, "04c_ordenes_compra_borrador")
        page.click("[data-act=approve] >> nth=0")
        page.wait_for_timeout(800)
        page.select_option("#po-status", "PENDIENTE")
        page.wait_for_timeout(800)
        page.click("[data-act=receive] >> nth=0")
        page.select_option("#po-status", "RECIBIDA")
        page.wait_for_timeout(900)
        shot(page, "04d_orden_recibida_actualiza_inventario")

        go(page, base, "chatbot")
        for question in ["¿Qué productos presentan riesgo de agotamiento?", "¿Qué sucursal tiene el menor nivel de ventas?"]:
            ask_chatbot(page, question)
        shot(page, "05a_chatbot_consultas")
        ask_chatbot(page, "¿Cuál es la capital de Francia?")
        shot(page, "05b_chatbot_sin_informacion")

        for agent, name in [("inventory", "06_agente_inventario"), ("commercial", "07_agente_comercial"),
                            ("coordinated", "07b_interaccion_agentes")]:
            go(page, base, "agentes")
            page.click(f"[data-run={agent}]")
            page.wait_for_selector("#a-result .ai-box", timeout=300000)
            page.evaluate("document.querySelector('#a-result').scrollIntoView()")
            shot(page, name)

        go(page, base, "inventario")
        page.check("#inv-alerts")
        shot(page, "08b_inventario_alertas")
        go(page, base, "bitacora")
        shot(page, "09_bitacora_trazabilidad")
        go(page, base, "dashboard")
        page.select_option("#f-branch", index=4)
        page.click("#f-apply")
        page.wait_for_timeout(1500)
        shot(page, "08_dashboard_filtrado_sucursal", full=True)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    run(parser.parse_args().url)

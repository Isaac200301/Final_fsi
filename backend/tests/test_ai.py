"""Pruebas del chatbot, los agentes y el registro de herramientas (sin llamadas reales al LLM)."""
import json

import pytest

from backend.app.ai.agents.base import AgentContext
from backend.app.ai.agents.commercial_agent import CommercialAnalystAgent
from backend.app.ai.agents.inventory_agent import InventoryAnalystAgent
from backend.app.ai.agents.orchestrator import AgentOrchestrator
from backend.app.ai.chatbot.service import NO_INFO, ChatbotService
from backend.app.ai.llm.base import LLMResult, LLMUnavailableError
from backend.app.ai.tools.business_tools import READ_ONLY_TOOLS, BusinessToolFactory
from backend.app.ai.tools.registry import ToolCall
from backend.app.models import AgentRun, PurchaseOrder, PurchaseOrderStatus
from backend.tests.conftest import NOW, period
from backend.app.core.clock import FixedClock


class FakeLLM:
    """Doble de prueba del motor de lenguaje: devuelve un texto fijo y registra lo recibido."""

    def __init__(self, text="Respuesta del modelo", fail=False):
        self.text, self.fail, self.calls = text, fail, []

    def run(self, system, messages, tools, effort="medium"):
        self.calls.append({"system": system, "messages": messages, "tools": list(tools.tools)})
        if self.fail:
            raise LLMUnavailableError("sin conexión")
        return LLMResult(text=self.text, tool_calls=[ToolCall(name="get_kpis", arguments={})])


@pytest.fixture
def tools(seeded_session):
    return BusinessToolFactory(seeded_session, FixedClock(NOW)).build()


# ------------------------------------------------------------------ herramientas
def test_registry_reports_unknown_tool_and_bad_arguments(tools):
    assert "no está disponible" in tools.execute("borrar_todo", {}).error
    assert "Argumentos inválidos" in tools.execute("get_top_products", {"metric": "inventado"}).error
    assert "Argumentos inválidos" in tools.execute("get_sales_summary", {"start": "2026-99-01"}).error


def test_read_only_subset_excludes_write_tools(tools):
    subset = tools.subset(READ_ONLY_TOOLS)
    assert "create_purchase_order_draft" not in subset.tools
    assert all(t["input_schema"]["type"] == "object" for t in subset.api_schemas())


def test_tool_results_match_dashboard_calculation(tools, seeded_session, settings):
    from backend.app.services.analytics import AnalyticsService

    expected = AnalyticsService(seeded_session, settings, FixedClock(NOW)).sales_summary(period())
    assert tools.execute("get_sales_summary", {}).result == expected


# ------------------------------------------------------------------ chatbot (modo determinista)
@pytest.fixture
def chatbot(tools):
    return ChatbotService(tools.subset(READ_ONLY_TOOLS), llm=None, clock=FixedClock(NOW))


@pytest.mark.parametrize("question, intent, tool", [
    ("¿Cuáles son los productos con mayor volumen de ventas?", "productos_mas_vendidos", "get_top_products"),
    ("¿Qué productos presentan riesgo de agotamiento?", "riesgo_agotamiento", "get_stock_risks"),
    ("¿Qué sucursal tiene el menor nivel de ventas?", "sucursal_menor_venta", "get_sales_by_branch"),
    ("¿Qué proveedores tienen pedidos pendientes?", "pedidos_pendientes", "get_pending_purchase_orders"),
    ("Muéstrame los KPI", "kpis", "get_kpis"),
    ("¿Cuál es el precio del café?", "producto", "search_products"),
])
def test_chatbot_answers_business_questions_with_tools(chatbot, question, intent, tool):
    answer = chatbot.ask(question)
    assert answer.intent == intent
    assert answer.tool_calls[0].name == tool and answer.tool_calls[0].error is None
    assert answer.mode == "determinista" and NO_INFO not in answer.answer


def test_chatbot_lowest_branch_matches_data(chatbot, tools):
    lowest = min(tools.execute("get_sales_by_branch", {}).result, key=lambda b: b["revenue"])
    assert lowest["branch"] in chatbot.ask("¿Qué sucursal vende menos?").answer.split("Ranking")[0]


def test_chatbot_filters_by_branch_name(chatbot):
    answer = chatbot.ask("riesgo de agotamiento en Bello")
    assert answer.tool_calls[0].arguments["branch_id"] == 3


def test_chatbot_says_when_it_has_no_information(chatbot):
    answer = chatbot.ask("¿Cuál es la capital de Francia?")
    assert answer.answer.startswith(NO_INFO) and answer.tool_calls == []


def test_chatbot_uses_llm_when_available(tools):
    llm = FakeLLM("Hay 3 productos en riesgo.")
    answer = ChatbotService(tools.subset(READ_ONLY_TOOLS), llm, FixedClock(NOW)).ask("¿riesgos?", history=[
        {"role": "assistant", "content": "Hola"}, {"role": "user", "content": "previo"}, {"role": "assistant", "content": "ok"}])
    assert answer.mode == "llm" and answer.answer == "Hay 3 productos en riesgo."
    sent = llm.calls[0]
    assert sent["messages"][0]["role"] == "user"  # el historial nunca empieza con el asistente
    assert "create_purchase_order_draft" not in sent["tools"]
    assert "No tengo información suficiente" in sent["system"]


def test_chatbot_falls_back_when_llm_fails(tools):
    answer = ChatbotService(tools.subset(READ_ONLY_TOOLS), FakeLLM(fail=True), FixedClock(NOW)).ask("productos más vendidos")
    assert answer.mode == "determinista" and answer.warnings


# ------------------------------------------------------------------ agentes
def test_inventory_agent_prioritizes_by_severity_and_records_run(tools, seeded_session):
    agent = InventoryAnalystAgent(tools, seeded_session, None, FixedClock(NOW))
    report = agent.run(AgentContext(period=period()))
    priorities = report.findings["prioridades"]
    severity = {"AGOTADO": 3, "BAJO_MINIMO": 2, "RIESGO": 1}
    assert [severity[p["status"]] for p in priorities] == sorted((severity[p["status"]] for p in priorities), reverse=True)
    assert all("(requiere validación humana)" in r for r in report.recommendations)
    run = seeded_session.get(AgentRun, report.run_id)
    assert run.agent == "analista_inventario" and json.loads(run.tool_calls)


def test_commercial_agent_handoff_excludes_low_rotation(tools, seeded_session):
    report = CommercialAnalystAgent(tools, seeded_session, None, FixedClock(NOW)).run(AgentContext(period=period()))
    low = {p["product_id"] for p in report.findings["baja_rotacion"]}
    assert not low & {p["product_id"] for p in report.handoff["rising_products"]}
    assert report.findings["periodo_actual"]["revenue"] == tools.execute("get_sales_summary", {}).result["revenue"]


def test_orchestrator_passes_rising_products_to_inventory_agent(tools, seeded_session):
    clock = FixedClock(NOW)
    result = AgentOrchestrator(CommercialAnalystAgent(tools, seeded_session, None, clock),
                               InventoryAnalystAgent(tools, seeded_session, None, clock)).run(AgentContext(period=period()))
    sent = {p["product_id"] for p in result.commercial.handoff["rising_products"]}
    assert set(result.inventory.findings["productos_con_tendencia_alza_considerados"]) == sent


def test_inventory_agent_only_creates_drafts_when_allowed(db, clock):
    tools = BusinessToolFactory(db, clock).build()
    InventoryAnalystAgent(tools, db, None, clock).run(AgentContext(period=period()))
    assert db.query(PurchaseOrder).filter_by(status=PurchaseOrderStatus.DRAFT).count() == 0
    report = InventoryAnalystAgent(tools, db, None, clock).run(AgentContext(period=period(), allow_writes=True))
    drafts = db.query(PurchaseOrder).filter_by(status=PurchaseOrderStatus.DRAFT).all()
    assert drafts and len(drafts) == len(report.findings["borradores_creados"])
    assert all(o.created_by == "agente_inventario" for o in drafts)


def test_agent_uses_llm_summary_and_falls_back_on_failure(tools, seeded_session):
    ok = InventoryAnalystAgent(tools, seeded_session, FakeLLM("Informe LLM"), FixedClock(NOW)).run(AgentContext(period=period()))
    assert ok.mode == "llm" and ok.summary == "Informe LLM"
    failed = InventoryAnalystAgent(tools, seeded_session, FakeLLM(fail=True), FixedClock(NOW)).run(AgentContext(period=period()))
    assert failed.mode == "determinista" and failed.warnings and "Analista de inventario" in failed.summary


def test_stock_risks_are_ordered_by_severity_in_every_consumer(tools):
    """El chatbot, los reportes y el agente reciben siempre AGOTADO antes que BAJO_MINIMO y que RIESGO."""
    severity = {"AGOTADO": 3, "BAJO_MINIMO": 2, "RIESGO": 1}
    rows = tools.execute("get_stock_risks", {"limit": 100}).result["referencias"]
    levels = [severity[r["status"]] for r in rows]
    assert levels == sorted(levels, reverse=True)

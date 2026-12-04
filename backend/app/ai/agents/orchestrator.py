"""Coordinación entre agentes: el Analista comercial entrega sus hallazgos al Analista de inventario.

Mecanismo de interacción (handoff secuencial):
  1. El Analista comercial detecta productos con demanda en alza y sucursales en caída.
  2. Esa información se pasa como contexto estructurado al Analista de inventario.
  3. El Analista de inventario ajusta prioridades y cantidades de reposición con base en ella.
"""
from dataclasses import dataclass

from backend.app.ai.agents.base import AgentContext, AgentReport
from backend.app.ai.agents.commercial_agent import CommercialAnalystAgent
from backend.app.ai.agents.inventory_agent import InventoryAnalystAgent


@dataclass
class CoordinatedReport:
    commercial: AgentReport
    inventory: AgentReport

    def to_dict(self) -> dict:
        return {
            "flow": ["analista_comercial", "handoff", "analista_inventario"],
            "handoff": self.commercial.handoff,
            "commercial": self.commercial.to_dict(),
            "inventory": self.inventory.to_dict(),
        }


class AgentOrchestrator:
    def __init__(self, commercial: CommercialAnalystAgent, inventory: InventoryAnalystAgent):
        self._commercial = commercial
        self._inventory = inventory

    def run(self, context: AgentContext) -> CoordinatedReport:
        commercial_report = self._commercial.run(AgentContext(period=context.period, request=context.request))
        inventory_context = AgentContext(period=context.period, request=context.request,
                                         handoff=commercial_report.handoff, allow_writes=context.allow_writes)
        return CoordinatedReport(commercial=commercial_report, inventory=self._inventory.run(inventory_context))

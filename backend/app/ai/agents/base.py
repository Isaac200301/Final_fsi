"""Base de los agentes de IA (patrón Template Method).

Flujo de cada ejecución:
  1. Análisis determinista: el agente invoca sus herramientas y calcula hallazgos verificables.
  2. Si hay modelo de lenguaje, este redacta el informe consultando las mismas herramientas.
     Si no hay modelo o falla, se genera un informe con plantillas (modo determinista).
  3. La ejecución queda registrada en agent_runs (trazabilidad).
"""
import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from backend.app.ai.llm.base import LLMUnavailableError, ToolCallingLLM
from backend.app.ai.tools.registry import ToolCall, ToolRegistry
from backend.app.core.clock import Clock, SystemClock
from backend.app.models import AgentRun
from backend.app.repositories.traceability import AgentRunRepository
from backend.app.schemas.common import PeriodFilter

logger = logging.getLogger(__name__)

HUMAN_VALIDATION_NOTICE = (
    "Contenido generado por un agente de IA. Las recomendaciones son sugerencias y requieren "
    "validación de una persona responsable antes de ejecutarse."
)

COMMON_RULES = """Reglas obligatorias:
- Responde en español, en formato Markdown breve (títulos cortos y viñetas). No uses LaTeX, tablas ni símbolos $; escribe las fórmulas en texto plano.
- Usa ÚNICAMENTE datos obtenidos con las herramientas. No inventes cifras, productos ni sucursales.
- Si un dato no está disponible, dilo explícitamente.
- Cita las cifras clave (valores, porcentajes, fechas) para que puedan contrastarse con el dashboard.
- Marca cada recomendación con la etiqueta "(requiere validación humana)".
- Moneda: pesos colombianos (COP)."""


@dataclass
class AgentContext:
    period: PeriodFilter
    request: str = ""
    handoff: dict = field(default_factory=dict)  # información recibida de otro agente
    allow_writes: bool = False


@dataclass
class AgentReport:
    agent: str
    title: str
    mode: str
    summary: str
    findings: dict
    recommendations: list[str]
    tool_calls: list[ToolCall]
    handoff: dict = field(default_factory=dict)  # información que este agente entrega a otros
    notice: str = HUMAN_VALIDATION_NOTICE
    warnings: list[str] = field(default_factory=list)
    run_id: int | None = None

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id, "agent": self.agent, "title": self.title, "mode": self.mode,
            "summary": self.summary, "findings": self.findings, "recommendations": self.recommendations,
            "tool_calls": [c.to_dict() for c in self.tool_calls], "handoff": self.handoff,
            "notice": self.notice, "warnings": self.warnings, "ai_generated": True,
        }


@dataclass
class Analysis:
    """Resultado del análisis determinista de un agente."""

    findings: dict
    recommendations: list[str]
    summary: str
    handoff: dict = field(default_factory=dict)


class BaseAgent(ABC):
    name: str
    title: str
    tool_names: list[str]
    write_tool_names: list[str] = []
    effort: str = "medium"

    def __init__(self, tools: ToolRegistry, session: Session, llm: ToolCallingLLM | None = None,
                 clock: Clock | None = None):
        self._all_tools = tools
        self._session = session
        self._llm = llm
        self._clock = clock or SystemClock()
        self._calls: list[ToolCall] = []

    # ------------------------------------------------------------------ plantilla
    def run(self, context: AgentContext) -> AgentReport:
        self._calls = []
        analysis = self.analyze(context)
        mode, summary, warnings, calls = "determinista", analysis.summary, [], list(self._calls)
        if self._llm is not None:
            try:
                result = self._llm.run(self.system_prompt(), [{"role": "user", "content": self.llm_prompt(context, analysis)}],
                                       self._tools_for(context), effort=self.effort)
                if result.text:
                    mode, summary = "llm", result.text
                    calls += result.tool_calls
            except LLMUnavailableError as exc:
                logger.warning("Agente %s en modo determinista: %s", self.name, exc)
                warnings.append(f"Modelo de lenguaje no disponible ({exc}); se generó el informe en modo determinista.")
        report = AgentReport(agent=self.name, title=self.title, mode=mode, summary=summary,
                             findings=analysis.findings, recommendations=analysis.recommendations,
                             tool_calls=calls, handoff=analysis.handoff, warnings=warnings)
        report.run_id = self._record(context, report)
        return report

    # ------------------------------------------------------------------ ganchos
    @abstractmethod
    def analyze(self, context: AgentContext) -> Analysis:
        """Análisis determinista y verificable con las herramientas del agente."""

    @abstractmethod
    def role_description(self) -> str:
        """Responsabilidad y criterios del agente (se usan en el prompt del modelo)."""

    def system_prompt(self) -> str:
        return f"Eres el {self.title} de la cadena de supermercados ficticia MercaRío.\n{self.role_description()}\n\n{COMMON_RULES}"

    def llm_prompt(self, context: AgentContext, analysis: Analysis) -> str:
        parts = [
            f"Periodo de análisis: {context.period.start} a {context.period.end}"
            + (f", sucursal id {context.period.branch_id}." if context.period.branch_id else ", todas las sucursales."),
            f"Solicitud del usuario: {context.request or 'Análisis estándar del periodo.'}",
            "Pre-análisis calculado por el sistema (verificable, úsalo como base y amplíalo con herramientas si lo necesitas):",
            json.dumps({"hallazgos": analysis.findings, "recomendaciones": analysis.recommendations},
                       ensure_ascii=False, default=str)[:15000],
        ]
        if context.handoff:
            parts.append("Información recibida de otro agente:\n" + json.dumps(context.handoff, ensure_ascii=False, default=str))
        parts.append("Redacta el informe final.")
        return "\n\n".join(parts)

    # ------------------------------------------------------------------ utilidades
    def _tools_for(self, context: AgentContext) -> ToolRegistry:
        names = self.tool_names + (self.write_tool_names if context.allow_writes else [])
        return self._all_tools.subset(names)

    def call(self, name: str, **arguments):
        """Invoca una herramienta y registra la llamada; propaga los errores de negocio."""
        call = self._all_tools.execute(name, arguments)
        self._calls.append(call)
        if call.error:
            raise ValueError(call.error)
        return call.result

    @staticmethod
    def period_args(context: AgentContext) -> dict:
        p = context.period
        args = {"start": p.start.isoformat(), "end": p.end.isoformat()}
        if p.branch_id:
            args["branch_id"] = p.branch_id
        return args

    def _record(self, context: AgentContext, report: AgentReport) -> int:
        run = AgentRunRepository(self._session).add(AgentRun(
            created_at=self._clock.now(), agent=self.name, mode=report.mode,
            request=json.dumps({"request": context.request, "start": context.period.start,
                                "end": context.period.end, "branch_id": context.period.branch_id,
                                "handoff": bool(context.handoff)}, ensure_ascii=False, default=str),
            summary=report.summary,
            tool_calls=json.dumps([c.to_dict() for c in report.tool_calls], ensure_ascii=False, default=str),
            findings=json.dumps(report.findings, ensure_ascii=False, default=str),
        ))
        self._session.commit()
        return run.id

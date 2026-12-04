"""Chatbot empresarial: responde en lenguaje natural con datos reales del ERP."""
import logging
import re
from dataclasses import dataclass, field

from backend.app.ai.chatbot.intents import HELP_TEXT, build_intents, period_args
from backend.app.ai.llm.base import LLMUnavailableError, ToolCallingLLM
from backend.app.ai.tools.registry import ToolCall, ToolRegistry
from backend.app.core.clock import Clock, SystemClock
from backend.app.core.text import normalize

logger = logging.getLogger(__name__)

NO_INFO = "No tengo información suficiente en el sistema para responder esa pregunta."
AI_NOTICE = "Respuesta generada por IA a partir de los datos del sistema. Verifique antes de tomar decisiones."

SYSTEM_PROMPT = """Eres el asistente virtual del ERP de MercaRío, una cadena de supermercados ficticia con sucursales en el Valle de Aburrá y el Oriente antioqueño.
Respondes preguntas de empleados y directivos sobre ventas, inventario, proveedores, clientes y KPI.

Reglas:
- Consulta SIEMPRE las herramientas para obtener datos; nunca inventes cifras ni nombres.
- Si las herramientas no permiten responder, di literalmente: "{no_info}" y explica qué sí puedes responder.
- Si la pregunta no tiene relación con el negocio o el sistema, responde también con "{no_info}" y explica qué sí puedes responder. No respondas con conocimiento general aunque lo tengas: solo hablas con datos del sistema.
- Hoy es {today}. Si no se indica periodo, usa los últimos 30 días e indícalo.
- Responde en español, de forma breve (máximo 12 líneas), con cifras en COP y viñetas cuando ayuden. No uses LaTeX ni tablas.
- Si das recomendaciones, indica que requieren validación humana."""


@dataclass
class ChatAnswer:
    answer: str
    mode: str
    intent: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    notice: str = AI_NOTICE
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"answer": self.answer, "mode": self.mode, "intent": self.intent, "ai_generated": True,
                "tool_calls": [c.to_dict() for c in self.tool_calls], "notice": self.notice, "warnings": self.warnings}


class ChatbotService:
    MAX_HISTORY_TURNS = 10

    def __init__(self, tools: ToolRegistry, llm: ToolCallingLLM | None = None, clock: Clock | None = None):
        self._tools = tools
        self._llm = llm
        self._clock = clock or SystemClock()
        self._branches = {normalize(b["name"].replace("MercaRío", "")).strip(): b["id"]
                          for b in tools.execute("list_branches", {}).result or []}
        self._intents = build_intents(lambda text: period_args(text, self._clock.today()), self._branch_args)

    def ask(self, question: str, history: list[dict] | None = None) -> ChatAnswer:
        question = question.strip()
        warnings = []
        if self._llm is not None:
            try:
                return self._ask_llm(question, history or [])
            except LLMUnavailableError as exc:
                logger.warning("Chatbot en modo determinista: %s", exc)
                warnings.append(f"Modelo de lenguaje no disponible ({exc}); respuesta en modo determinista.")
        answer = self._ask_rules(question)
        answer.warnings = warnings
        return answer

    # ------------------------------------------------------------------ modo LLM
    def _ask_llm(self, question: str, history: list[dict]) -> ChatAnswer:
        messages = [{"role": turn["role"], "content": turn["content"]}
                    for turn in history[-self.MAX_HISTORY_TURNS * 2:] if turn.get("role") in {"user", "assistant"} and turn.get("content")]
        while messages and messages[0]["role"] != "user":
            messages.pop(0)
        messages.append({"role": "user", "content": question})
        system = SYSTEM_PROMPT.format(no_info=NO_INFO, today=self._clock.today().isoformat())
        result = self._llm.run(system, messages, self._tools, effort="low")
        if not result.text:
            raise LLMUnavailableError("Respuesta vacía del modelo")
        return ChatAnswer(answer=result.text, mode="llm", tool_calls=result.tool_calls)

    # ------------------------------------------------------------------ modo determinista
    def _ask_rules(self, question: str) -> ChatAnswer:
        text = normalize(question)
        if re.search(r"\b(ayuda|que puedes|que sabes|hola)\b", text):
            return ChatAnswer(answer=HELP_TEXT, mode="determinista", intent="ayuda")
        scored = [(intent.score(text), i, intent) for i, intent in enumerate(self._intents)]
        best_score, _, intent = max(scored, key=lambda s: (s[0], -s[1]))
        if best_score == 0:
            return ChatAnswer(answer=f"{NO_INFO}\n\n{HELP_TEXT}", mode="determinista", intent=None)
        call = self._tools.execute(intent.tool, intent.build_args(text, {}))
        if call.error:
            return ChatAnswer(answer=f"{NO_INFO} Detalle: {call.error}", mode="determinista", intent=intent.name, tool_calls=[call])
        return ChatAnswer(answer=intent.format(call.result), mode="determinista", intent=intent.name, tool_calls=[call])

    def _branch_args(self, text: str) -> dict:
        for name, branch_id in self._branches.items():
            if name and name in text:
                return {"branch_id": branch_id}
        return {}

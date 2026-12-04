"""Contrato del motor de lenguaje (inversión de dependencias: los agentes no conocen al proveedor)."""
from dataclasses import dataclass, field
from typing import Protocol

from backend.app.ai.tools.registry import ToolCall, ToolRegistry


class LLMUnavailableError(Exception):
    """El modelo no está configurado o falló; el llamador debe usar el modo determinista."""


@dataclass
class LLMResult:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)


class ToolCallingLLM(Protocol):
    def run(self, system: str, messages: list[dict], tools: ToolRegistry, effort: str = "medium") -> LLMResult:
        """Ejecuta el ciclo pregunta → llamadas a herramientas → respuesta final."""
        ...

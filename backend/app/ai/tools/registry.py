"""Registro de herramientas (function calling) que conectan la IA con las funciones de negocio.

Cada herramienta declara su esquema JSON (lo que ve el modelo) y un manejador Python que
ejecuta la consulta real sobre la base de datos. Ninguna herramienta devuelve datos inventados.
"""
import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_schema: dict
    handler: Callable[..., Any]
    writes_data: bool = False

    def to_api_schema(self) -> dict:
        return {"name": self.name, "description": self.description, "input_schema": self.input_schema}


@dataclass
class ToolCall:
    """Traza de una invocación: qué herramienta se usó, con qué argumentos y qué devolvió."""

    name: str
    arguments: dict
    result: Any = None
    error: str | None = None

    def to_dict(self) -> dict:
        return {"name": self.name, "arguments": self.arguments, "error": self.error}


@dataclass
class ToolRegistry:
    tools: dict[str, Tool] = field(default_factory=dict)

    def register(self, tool: Tool) -> None:
        if tool.name in self.tools:
            raise ValueError(f"Herramienta duplicada: {tool.name}")
        self.tools[tool.name] = tool

    def subset(self, names: Iterable[str]) -> "ToolRegistry":
        """Devuelve un registro con solo las herramientas permitidas (mínimo privilegio por agente)."""
        names = list(names)
        missing = [n for n in names if n not in self.tools]
        if missing:
            raise KeyError(f"Herramientas no registradas: {missing}")
        return ToolRegistry({n: self.tools[n] for n in names})

    def api_schemas(self) -> list[dict]:
        return [tool.to_api_schema() for tool in self.tools.values()]

    def execute(self, name: str, arguments: dict | None) -> ToolCall:
        call = ToolCall(name=name, arguments=dict(arguments or {}))
        tool = self.tools.get(name)
        if tool is None:
            call.error = f"La herramienta '{name}' no está disponible"
            return call
        try:
            call.result = tool.handler(**call.arguments)
        except (TypeError, ValueError, LookupError) as exc:
            call.error = f"Argumentos inválidos para {name}: {exc}"
        except Exception as exc:  # errores de negocio (DomainError) u otros: se informan al modelo, no se ocultan
            call.error = getattr(exc, "message", str(exc))
        return call

    @staticmethod
    def serialize(call: ToolCall, max_chars: int = 12000) -> str:
        payload = {"error": call.error} if call.error else call.result
        text = json.dumps(payload, ensure_ascii=False, default=str)
        if len(text) > max_chars:
            text = text[:max_chars] + '… (resultado recortado; use filtros o un "limit" menor)'
        return text

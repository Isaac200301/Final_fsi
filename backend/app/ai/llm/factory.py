"""Selecciona la implementación del motor de lenguaje según la configuración (abierto/cerrado)."""
from collections.abc import Callable

from backend.app.ai.llm.base import ToolCallingLLM
from backend.app.core.config import Settings


def _anthropic(settings: Settings) -> ToolCallingLLM:
    from backend.app.ai.llm.anthropic_client import AnthropicToolLoop

    return AnthropicToolLoop(settings)


def _gemini(settings: Settings) -> ToolCallingLLM:
    from backend.app.ai.llm.gemini_client import GeminiToolLoop

    return GeminiToolLoop(settings)


PROVIDERS: dict[str, Callable[[Settings], ToolCallingLLM]] = {"anthropic": _anthropic, "gemini": _gemini}


def build_llm(settings: Settings) -> ToolCallingLLM | None:
    """Devuelve el motor si hay credencial; None activa el modo determinista."""
    return PROVIDERS[settings.llm_provider](settings) if settings.llm_enabled else None

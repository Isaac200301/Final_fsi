"""Implementación del motor de lenguaje con la API de Claude (Anthropic) y llamadas a funciones."""
import logging

import anthropic

from backend.app.ai.llm.base import LLMResult, LLMUnavailableError
from backend.app.ai.tools.registry import ToolRegistry
from backend.app.core.config import Settings

logger = logging.getLogger(__name__)

FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AnthropicToolLoop:
    def __init__(self, settings: Settings, client: anthropic.Anthropic | None = None):
        if not settings.llm_enabled and client is None:
            raise LLMUnavailableError("ANTHROPIC_API_KEY no está configurada")
        self._settings = settings
        self._client = client or anthropic.Anthropic(api_key=settings.anthropic_api_key, timeout=120.0)

    def run(self, system: str, messages: list[dict], tools: ToolRegistry, effort: str = "medium") -> LLMResult:
        conversation = list(messages)
        calls = []
        for _ in range(self._settings.agent_max_iterations):
            response = self._create(system, conversation, tools, effort)
            if response.stop_reason == "refusal":
                raise LLMUnavailableError("El modelo declinó la solicitud")
            conversation.append({"role": "assistant", "content": response.content})
            if response.stop_reason == "pause_turn":
                continue
            tool_uses = [block for block in response.content if block.type == "tool_use"]
            if response.stop_reason != "tool_use" or not tool_uses:
                text = "\n".join(block.text for block in response.content if block.type == "text").strip()
                return LLMResult(text=text, tool_calls=calls)
            results = []
            for block in tool_uses:
                call = tools.execute(block.name, block.input)
                calls.append(call)
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": tools.serialize(call), "is_error": call.error is not None})
            conversation.append({"role": "user", "content": results})
        raise LLMUnavailableError("Se alcanzó el número máximo de iteraciones del agente")

    def _create(self, system: str, conversation: list[dict], tools: ToolRegistry, effort: str):
        try:
            return self._client.beta.messages.create(
                model=self._settings.llm_model,
                max_tokens=self._settings.llm_max_tokens,
                system=system,
                messages=conversation,
                tools=tools.api_schemas(),
                output_config={"effort": effort},
                betas=[FALLBACK_BETA],
                fallbacks="default",
            )
        except anthropic.AuthenticationError as exc:
            raise LLMUnavailableError("Credencial de Anthropic inválida") from exc
        except anthropic.RateLimitError as exc:
            raise LLMUnavailableError("Límite de uso de la API alcanzado") from exc
        except anthropic.APIStatusError as exc:
            logger.warning("Error de la API de Claude (%s): %s", exc.status_code, exc.message)
            raise LLMUnavailableError(f"Error de la API ({exc.status_code})") from exc
        except anthropic.APIConnectionError as exc:
            raise LLMUnavailableError("Sin conexión con la API de Claude") from exc


def build_llm(settings: Settings) -> AnthropicToolLoop | None:
    """Devuelve el motor si hay credencial; None activa el modo determinista."""
    return AnthropicToolLoop(settings) if settings.llm_enabled else None

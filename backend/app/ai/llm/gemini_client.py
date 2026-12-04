"""Implementación del motor de lenguaje con la API de Gemini (Google) y llamadas a funciones.

Usa la API REST generateContent mediante httpx. Los esquemas de las herramientas se adaptan al
subconjunto OpenAPI que acepta Gemini; la ejecución de cada función sigue en ToolRegistry.
"""
import logging
import time
from collections.abc import Callable

import httpx

from backend.app.ai.llm.base import LLMResult, LLMUnavailableError
from backend.app.ai.tools.registry import ToolRegistry
from backend.app.core.config import Settings

logger = logging.getLogger(__name__)

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
UNSUPPORTED_SCHEMA_KEYS = {"additionalProperties"}
TRANSIENT_STATUS = {500, 502, 503, 504}  # saturación temporal: vale la pena reintentar
RETRY_DELAYS = (2.0, 5.0)
BLOCKED_FINISH_REASONS = {"SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII"}


def to_gemini_schema(schema: dict) -> dict:
    """Elimina las claves de JSON Schema que Gemini no admite, de forma recursiva."""
    clean = {}
    for key, value in schema.items():
        if key in UNSUPPORTED_SCHEMA_KEYS or (key == "required" and not value):
            continue
        if key == "properties":
            value = {name: to_gemini_schema(prop) for name, prop in value.items()}
        elif key == "items":
            value = to_gemini_schema(value)
        clean[key] = value
    return clean


def function_declarations(tools: ToolRegistry) -> list[dict]:
    declarations = []
    for tool in tools.tools.values():
        declaration = {"name": tool.name, "description": tool.description}
        if tool.input_schema.get("properties"):  # Gemini rechaza objetos sin propiedades
            declaration["parameters"] = to_gemini_schema(tool.input_schema)
        declarations.append(declaration)
    return declarations


def to_gemini_contents(messages: list[dict]) -> list[dict]:
    """Convierte el historial (roles user/assistant con texto) al formato de Gemini."""
    return [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": str(m["content"])}]}
            for m in messages]


class GeminiToolLoop:
    def __init__(self, settings: Settings, client: httpx.Client | None = None,
                 sleep: Callable[[float], None] = time.sleep):
        if not settings.llm_enabled and client is None:
            raise LLMUnavailableError("GOOGLE_API_KEY no está configurada")
        self._settings = settings
        self._client = client or httpx.Client(timeout=120.0)
        self._sleep = sleep

    def run(self, system: str, messages: list[dict], tools: ToolRegistry, effort: str = "medium") -> LLMResult:
        contents = to_gemini_contents(messages)
        declarations = function_declarations(tools)
        calls = []
        for _ in range(self._settings.agent_max_iterations):
            content = self._generate(system, contents, declarations)
            contents.append(content)  # se conserva completo (incluye firmas de razonamiento)
            parts = content.get("parts", [])
            function_calls = [p["functionCall"] for p in parts if "functionCall" in p]
            if not function_calls:
                text = "\n".join(p["text"] for p in parts if "text" in p and not p.get("thought")).strip()
                return LLMResult(text=text, tool_calls=calls)
            responses = []
            for fc in function_calls:
                call = tools.execute(fc["name"], fc.get("args"))
                calls.append(call)
                responses.append({"functionResponse": {"name": fc["name"],
                                                       "response": {"result": tools.serialize(call)}}})
            contents.append({"role": "user", "parts": responses})
        raise LLMUnavailableError("Se alcanzó el número máximo de iteraciones del agente")

    def _generate(self, system: str, contents: list[dict], declarations: list[dict]) -> dict:
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
                "generationConfig": {"maxOutputTokens": self._settings.llm_max_tokens}}
        if declarations:
            body["tools"] = [{"functionDeclarations": declarations}]
        response = self._post_with_retries(body)
        if response.status_code in (401, 403):
            raise LLMUnavailableError("Credencial de Google inválida")
        if response.status_code == 429:
            raise LLMUnavailableError("Límite de uso de la API alcanzado")
        if response.status_code >= 400:
            logger.warning("Error de la API de Gemini (%s): %s", response.status_code, response.text[:500])
            raise LLMUnavailableError(f"Error de la API ({response.status_code})")
        data = response.json()
        candidates = data.get("candidates") or []
        if not candidates or candidates[0].get("finishReason") in BLOCKED_FINISH_REASONS:
            raise LLMUnavailableError("El modelo declinó la solicitud")
        content = candidates[0].get("content") or {}
        content.setdefault("role", "model")
        content.setdefault("parts", [])
        return content

    def _post_with_retries(self, body: dict) -> httpx.Response:
        url = API_URL.format(model=self._settings.model_name)
        headers = {"x-goog-api-key": self._settings.llm_api_key}
        for delay in (*RETRY_DELAYS, None):
            try:
                response = self._client.post(url, json=body, headers=headers)
            except httpx.HTTPError as exc:
                raise LLMUnavailableError("Sin conexión con la API de Gemini") from exc
            if response.status_code not in TRANSIENT_STATUS or delay is None:
                return response
            logger.info("Gemini respondió %s; reintento en %.0f s", response.status_code, delay)
            self._sleep(delay)
        return response

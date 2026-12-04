"""Pruebas de los proveedores del motor de lenguaje (sin red: respuestas HTTP simuladas)."""
import httpx
import pytest

from backend.app.ai.llm.base import LLMUnavailableError
from backend.app.ai.llm.factory import build_llm
from backend.app.ai.llm.gemini_client import GeminiToolLoop, function_declarations, to_gemini_schema
from backend.app.ai.tools.business_tools import READ_ONLY_TOOLS, BusinessToolFactory
from backend.app.core.clock import FixedClock
from backend.app.core.config import Settings
from backend.tests.conftest import NOW


def gemini_settings(**overrides) -> Settings:
    return Settings(_env_file=None, llm_provider="gemini", google_api_key="clave-de-prueba", **overrides)


def candidate(*parts, finish="STOP") -> httpx.Response:
    return httpx.Response(200, json={"candidates": [{"content": {"role": "model", "parts": list(parts)},
                                                     "finishReason": finish}]})


class ScriptedTransport:
    """Devuelve respuestas en orden y guarda los cuerpos enviados."""

    def __init__(self, *responses: httpx.Response):
        self.responses, self.requests = list(responses), []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.responses.pop(0)


def gemini_loop(transport: ScriptedTransport, **overrides) -> GeminiToolLoop:
    client = httpx.Client(transport=httpx.MockTransport(transport))
    return GeminiToolLoop(gemini_settings(**overrides), client, sleep=lambda _seconds: None)


@pytest.fixture
def tools(seeded_session):
    return BusinessToolFactory(seeded_session, FixedClock(NOW)).build().subset(READ_ONLY_TOOLS)


def test_factory_selects_provider_and_model_from_settings():
    assert build_llm(Settings(_env_file=None, anthropic_api_key="", google_api_key="")) is None
    assert type(build_llm(gemini_settings())).__name__ == "GeminiToolLoop"
    assert type(build_llm(Settings(_env_file=None, anthropic_api_key="x"))).__name__ == "AnthropicToolLoop"
    assert gemini_settings().model_name.startswith("gemini")
    assert gemini_settings(llm_model="otro-modelo").model_name == "otro-modelo"
    # La clave de un proveedor no habilita al otro
    assert not Settings(_env_file=None, llm_provider="gemini", anthropic_api_key="x", google_api_key="").llm_enabled


def test_schemas_are_adapted_to_gemini_subset(tools):
    schema = {"type": "object", "additionalProperties": False, "required": [],
              "properties": {"items": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                                                   "properties": {"q": {"type": "integer"}}}}}}
    assert "additionalProperties" not in str(to_gemini_schema(schema))
    assert "required" not in to_gemini_schema(schema)
    declarations = {d["name"]: d for d in function_declarations(tools)}
    assert "parameters" not in declarations["list_branches"]  # objeto sin propiedades
    assert declarations["get_top_products"]["parameters"]["properties"]["metric"]["enum"]


def test_tool_loop_executes_function_calls_and_returns_final_text(tools):
    transport = ScriptedTransport(
        candidate({"functionCall": {"name": "list_branches", "args": {}}}),
        candidate({"text": "Hay sucursales registradas."}))
    result = gemini_loop(transport).run("sistema", [{"role": "user", "content": "¿Qué sucursales hay?"}], tools)

    assert result.text == "Hay sucursales registradas."
    assert [c.name for c in result.tool_calls] == ["list_branches"]
    assert result.tool_calls[0].error is None
    body = transport.requests[1].content.decode()
    assert "functionResponse" in body and transport.requests[0].headers["x-goog-api-key"] == "clave-de-prueba"


@pytest.mark.parametrize("response, message", [
    (httpx.Response(403, json={}), "Credencial"),
    (httpx.Response(429, json={}), "Límite"),
    (httpx.Response(404, json={"error": {"message": "modelo no existe"}}), "404"),
    (candidate({"text": ""}, finish="SAFETY"), "declinó"),
])
def test_api_failures_raise_llm_unavailable(tools, response, message):
    with pytest.raises(LLMUnavailableError, match=message):
        gemini_loop(ScriptedTransport(response)).run("s", [{"role": "user", "content": "hola"}], tools)


def test_transient_errors_are_retried_before_giving_up(tools):
    transport = ScriptedTransport(httpx.Response(503, json={}), candidate({"text": "Listo"}))
    assert gemini_loop(transport).run("s", [{"role": "user", "content": "hola"}], tools).text == "Listo"

    always_busy = ScriptedTransport(*(httpx.Response(503, json={}) for _ in range(3)))
    with pytest.raises(LLMUnavailableError, match="503"):
        gemini_loop(always_busy).run("s", [{"role": "user", "content": "hola"}], tools)
    assert len(always_busy.requests) == 3


def test_tool_loop_stops_after_max_iterations(tools):
    call = {"functionCall": {"name": "list_branches", "args": {}}}
    transport = ScriptedTransport(*(candidate(call) for _ in range(2)))
    with pytest.raises(LLMUnavailableError, match="máximo"):
        gemini_loop(transport, agent_max_iterations=2).run("s", [{"role": "user", "content": "hola"}], tools)

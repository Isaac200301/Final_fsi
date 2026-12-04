"""Configuración centralizada de la aplicación (leída desde variables de entorno / .env)."""
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_MODELS = {"anthropic": "claude-opus-5-5", "gemini": "gemini-3.5-flash-lite"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "MercaRío ERP"
    database_url: str = "sqlite:///./supermercado.db"

    # Proveedor del modelo de lenguaje: "anthropic" (Claude) o "gemini" (Google).
    llm_provider: Literal["anthropic", "gemini"] = "anthropic"
    anthropic_api_key: str = ""
    google_api_key: str = ""
    # Si se deja vacío se usa el modelo por defecto del proveedor elegido.
    llm_model: str = ""
    llm_max_tokens: int = 16000
    agent_max_iterations: int = 8

    # Proporción de venta (unidades vendidas / (vendidas + existencias)) bajo la cual
    # un producto se considera de baja rotación en el periodo.
    low_rotation_threshold: float = 0.2
    # Días de cobertura mínimos: si las existencias cubren menos días de demanda, hay riesgo de agotamiento.
    stockout_coverage_days: int = 7

    @property
    def llm_api_key(self) -> str:
        key = self.google_api_key if self.llm_provider == "gemini" else self.anthropic_api_key
        return key.strip()

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_api_key)

    @property
    def model_name(self) -> str:
        return self.llm_model.strip() or DEFAULT_MODELS[self.llm_provider]


@lru_cache
def get_settings() -> Settings:
    return Settings()

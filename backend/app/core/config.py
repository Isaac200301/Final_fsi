"""Configuración centralizada de la aplicación (leída desde variables de entorno / .env)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "MercaRío ERP"
    database_url: str = "sqlite:///./supermercado.db"

    anthropic_api_key: str = ""
    llm_model: str = "claude-opus-5-5"
    llm_max_tokens: int = 16000
    agent_max_iterations: int = 8

    # Proporción de venta (unidades vendidas / (vendidas + existencias)) bajo la cual
    # un producto se considera de baja rotación en el periodo.
    low_rotation_threshold: float = 0.2
    # Días de cobertura mínimos: si las existencias cubren menos días de demanda, hay riesgo de agotamiento.
    stockout_coverage_days: int = 7

    @property
    def llm_enabled(self) -> bool:
        return bool(self.anthropic_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()

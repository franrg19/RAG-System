"""Configuración leída de las variables de entorno (o del .env de la raíz)."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=RAIZ / ".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str

    openrouter_api_key: str = ""
    llm_model: str = "anthropic/claude-sonnet-5.5"
    llm_fallback_model: str = ""
    embedding_model: str = "openai/text-embedding-3-small"

    admin_user: str = ""
    admin_password: str = ""
    secret_key: str = Field(min_length=32)
    session_timeout_minutes: int = Field(default=30, ge=1)

    clinic_name: str = "Mi Clínica"
    clinic_logo_url: str = ""
    contacto_responsable: str = "la persona responsable"


@lru_cache
def get_settings() -> Settings:
    return Settings()
